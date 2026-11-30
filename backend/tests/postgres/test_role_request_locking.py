"""Równoczesne decyzje o tym samym wniosku: blokada wiersza przepuszcza tylko jedną."""
import threading

import pytest
from sqlalchemy.orm import sessionmaker

from app.core.errors import Conflict
from app.identity import security
from app.identity.models import Role, RoleRequest, RoleRequestStatus, User
from app.identity.role_requests import approve, reject
from app.identity.schemas import RoleRequestApprove, RoleRequestReject

pytestmark = pytest.mark.postgres


def test_concurrent_approve_and_reject(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        pw = security.hash_password("dlugie-haslo-123")
        admin = User(email="a@x.pl", full_name="Admin", role=Role.ADMIN, hashed_password=pw)
        b1 = User(email="b1@x.pl", full_name="Zarząd 1", role=Role.BOARD, hashed_password=pw)
        b2 = User(email="b2@x.pl", full_name="Zarząd 2", role=Role.BOARD, hashed_password=pw)
        target = User(email="t@x.pl", full_name="Kandydat", role=Role.EMPLOYEE, hashed_password=pw)
        s.add_all([admin, b1, b2, target])
        s.flush()
        req = RoleRequest(user_id=target.id, requested_role=Role.RISK_MANAGER, previous_role=Role.EMPLOYEE,
                          justification="Nowy RM", requested_by_id=admin.id)
        s.add(req)
        s.commit()
        ids = (req.id, b1.id, b2.id, target.id)

    request_id, b1_id, b2_id, target_id = ids
    barrier = threading.Barrier(2)
    results: dict[str, str] = {}

    def run(name, fn):
        with Session() as s:
            actor = s.get(User, b1_id if name == "approve" else b2_id)
            barrier.wait()
            try:
                fn(s, actor)
                results[name] = "ok"
            except Conflict:
                results[name] = "conflict"

    t1 = threading.Thread(target=run, args=("approve", lambda s, a: approve(s, a, request_id, RoleRequestApprove())))
    t2 = threading.Thread(target=run, args=("reject", lambda s, a: reject(s, a, request_id, RoleRequestReject(note="Nie teraz"))))
    for t in (t1, t2):
        t.start()
    for t in (t1, t2):
        t.join()

    assert sorted(results.values()) == ["conflict", "ok"]
    with Session() as s:
        req = s.get(RoleRequest, request_id)
        role = s.get(User, target_id).role
    if results["approve"] == "ok":
        assert req.status == RoleRequestStatus.APPROVED and role == Role.RISK_MANAGER
    else:
        assert req.status == RoleRequestStatus.REJECTED and role == Role.EMPLOYEE


def test_pending_request_unique_index(migrate, pg_engine):
    from sqlalchemy.exc import IntegrityError

    migrate("head")
    Session = sessionmaker(bind=pg_engine)
    with Session() as s:
        pw = "x"
        admin = User(email="a@x.pl", full_name="Admin", role=Role.ADMIN, hashed_password=pw)
        target = User(email="t@x.pl", full_name="Kandydat", role=Role.EMPLOYEE, hashed_password=pw)
        s.add_all([admin, target])
        s.flush()
        for role in (Role.RISK_MANAGER, Role.AUDITOR):
            s.add(RoleRequest(user_id=target.id, requested_role=role, previous_role=Role.EMPLOYEE,
                              justification="x" * 10, requested_by_id=admin.id))
        with pytest.raises(IntegrityError):
            s.commit()
