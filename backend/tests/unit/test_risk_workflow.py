"""Cykl życia ryzyka: przejścia statusów i warunki zamknięcia."""
import pytest

from app.risks import workflow as wf


@pytest.mark.parametrize("current, target", [
    (wf.IDENTIFIED, wf.ASSESSED), (wf.IDENTIFIED, wf.CLOSED),
    (wf.ASSESSED, wf.TREATING), (wf.ASSESSED, wf.ASSESSED), (wf.ASSESSED, wf.CLOSED),
    (wf.TREATING, wf.ASSESSED), (wf.TREATING, wf.CLOSED),
    (wf.ACCEPTED, wf.CLOSED),
])
def test_allowed(current, target):
    wf.check_transition(current, target)


@pytest.mark.parametrize("current, target", [
    (wf.IDENTIFIED, wf.TREATING),    # strategia przed oceną
    (wf.IDENTIFIED, wf.ACCEPTED),
    (wf.CLOSED, wf.ASSESSED),        # zamknięte jest tylko do odczytu
    (wf.CLOSED, wf.CLOSED),
])
def test_denied(current, target):
    with pytest.raises(wf.TransitionError, match="Niedozwolona"):
        wf.check_transition(current, target)


def blockers(reason, status=wf.TREATING, plans=("verified",), residual=4, appetite=9):
    return wf.close_blockers(reason, status=status, plan_statuses=plans, residual_score=residual, appetite=appetite)


def test_reduced_ok():
    assert blockers(wf.REDUCED) == []


@pytest.mark.parametrize("kwargs, fragment", [
    ({"status": wf.ASSESSED}, "w postępowaniu"),
    ({"plans": ()}, "Brak zweryfikowanych zadań"),
    ({"plans": ("cancelled",)}, "Brak zweryfikowanych zadań"),   # anulowane niczego nie redukują
    ({"plans": ("verified", "submitted")}, "Niezakończone zadania: 1"),
    ({"residual": None}, "Brak oceny szczątkowej"),
    ({"residual": 10}, "ponad apetytem"),
])
def test_reduced_blockers(kwargs, fragment):
    found = blockers(wf.REDUCED, **kwargs)
    assert len(found) == 1 and fragment in found[0]


def test_no_longer_exists():
    assert blockers(wf.NO_LONGER_EXISTS, status=wf.IDENTIFIED, plans=(), residual=None) == []
    assert "niezakończone zadania (1)" in blockers(wf.NO_LONGER_EXISTS, plans=("verified", "assigned"))[0]


def test_closed_cannot_be_closed_again():
    assert blockers(wf.NO_LONGER_EXISTS, status=wf.CLOSED) == ["Ryzyko jest już zamknięte"]


def test_cancelled_tasks_do_not_block_closure():
    assert blockers(wf.REDUCED, plans=("verified", "cancelled")) == []
    assert blockers(wf.NO_LONGER_EXISTS, plans=("cancelled", "cancelled")) == []


def test_accepted_closure_needs_valid_acceptance():
    ok = wf.close_blockers(wf.ACCEPTED_REASON, status=wf.ACCEPTED, plan_statuses=(), residual_score=None,
                           appetite=9, acceptance_valid=True)
    assert ok == []
    no = wf.close_blockers(wf.ACCEPTED_REASON, status=wf.ACCEPTED, plan_statuses=("assigned",), residual_score=None,
                           appetite=9, acceptance_valid=False)
    assert "ważną akceptacją" in no[0] and "Niezakończone zadania: 1" in no[1]


def test_accepted_score_prefers_residual():
    assert wf.accepted_score(16, 6) == 6 and wf.accepted_score(16, None) == 16


def test_effective_status_expires():
    from datetime import date
    today = date(2026, 11, 13)
    assert wf.effective_acceptance_status("valid", date(2026, 11, 12), today) == "expired"
    assert wf.effective_acceptance_status("review_required", date(2026, 11, 12), today) == "expired"
    assert wf.effective_acceptance_status("valid", date(2026, 11, 13), today) == "valid"
    assert wf.effective_acceptance_status("revoked", date(2020, 1, 1), today) == "revoked"


def test_review_rules():
    assert wf.review_after_assessment(9, 9) is None and "wzrosła z 9 do 12" in wf.review_after_assessment(9, 12)
    assert wf.review_after_appetite(9, True, 6) is not None
    assert wf.review_after_appetite(9, True, 9) is None
    assert wf.review_after_appetite(16, False, 6) is None   # akceptacja zarządu ponad apetytem zostaje


def test_treating_blocker():
    assert wf.treating_blocker(True, 0) is not None
    assert wf.treating_blocker(True, 1) is None and wf.treating_blocker(False, 0) is None
