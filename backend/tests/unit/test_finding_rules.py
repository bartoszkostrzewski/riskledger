"""Cykl ustalenia audytowego."""
import pytest

from app.audit import finding_rules as fr


@pytest.mark.parametrize("current, target, classification", [
    (fr.OPEN, fr.ACTION_PLANNED, "minor_nonconformity"),
    (fr.OPEN, fr.CLOSED, "observation"),
    (fr.OPEN, fr.CLOSED, "good_practice"),
    (fr.ACTION_PLANNED, fr.ACTION_DONE, "major_nonconformity"),
    (fr.ACTION_DONE, fr.CLOSED, "major_nonconformity"),
    (fr.ACTION_DONE, fr.ACTION_PLANNED, "major_nonconformity"),   # odrzucenie wykonania
])
def test_allowed(current, target, classification):
    fr.check_transition(current, target, classification)


@pytest.mark.parametrize("current, target, classification, fragment", [
    (fr.OPEN, fr.CLOSED, "major_nonconformity", "po wykonaniu działania"),
    (fr.OPEN, fr.ACTION_DONE, "minor_nonconformity", "Niedozwolona"),
    (fr.ACTION_PLANNED, fr.CLOSED, "minor_nonconformity", "Niedozwolona"),
    (fr.CLOSED, fr.OPEN, "observation", "Niedozwolona"),
])
def test_denied(current, target, classification, fragment):
    with pytest.raises(fr.FindingTransitionError, match=fragment):
        fr.check_transition(current, target, classification)


def test_requires_action():
    assert fr.requires_action("major_nonconformity") and fr.requires_action("minor_nonconformity")
    assert not fr.requires_action("observation") and not fr.requires_action("good_practice")
