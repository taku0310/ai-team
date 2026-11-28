"""Covers the framework's single most important rule: Agent A can never
close a review item. Also covers ACCEPTED_RISK's human-only requirement."""
import testkit

import transition


def test_agent_a_cannot_close():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("FIX_APPLIED", "CLOSED", "agent_a", "High")


def test_agent_a_cannot_close_even_a_low_severity_item():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("OPEN", "CLOSED", "agent_a", "Low")


def test_agent_a_can_mark_fix_applied():
    # should not raise
    transition.validate_transition("OPEN", "FIX_APPLIED", "agent_a", "High")


def test_agent_a_can_dispute():
    transition.validate_transition("OPEN", "DISPUTED", "agent_a", "Medium")


def test_agent_b_can_close_after_fix_applied():
    transition.validate_transition("FIX_APPLIED", "CLOSED", "agent_b", "High")


def test_agent_a_cannot_withdraw_its_own_dispute():
    """DISPUTED -> OPEN is Agent B's call (docs/ai-design-review-rules.md: 'Agent Bが審査'), not a
    withdrawal Agent A can perform on itself."""
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("DISPUTED", "OPEN", "agent_a", "Medium")


def test_agent_b_can_resolve_a_dispute_to_open():
    transition.validate_transition("DISPUTED", "OPEN", "agent_b", "Medium")


def test_agent_b_cannot_bypass_the_human_gate_from_blocked_human():
    """REV-001 regression: agent_b must not be able to move a BLOCKED_HUMAN
    row straight to CLOSED with no human ever involved."""
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("BLOCKED_HUMAN", "CLOSED", "agent_b", "Critical")


def test_system_cannot_perform_an_unlisted_transition():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("OPEN", "FIX_APPLIED", "system", "High")


def test_human_actor_still_restricted_to_the_whitelist():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("CLOSED", "FIX_APPLIED", "human:taku", "High")


def test_agent_b_can_mark_open_blocked_human():
    transition.validate_transition("OPEN", "BLOCKED_HUMAN", "agent_b", "Critical")


def test_accepted_risk_requires_human_actor_even_for_agent_b():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("OPEN", "ACCEPTED_RISK", "agent_b", "Medium")


def test_accepted_risk_requires_human_actor_for_critical():
    with testkit.raises(transition.TransitionRejected):
        transition.validate_transition("OPEN", "ACCEPTED_RISK", "agent_a", "Critical")


def test_accepted_risk_allowed_for_human_actor():
    transition.validate_transition("OPEN", "ACCEPTED_RISK", "human:taku", "Critical")


def test_apply_transition_end_to_end_rejects_agent_a_close():
    rows = [
        {
            "review_id": "REV-001",
            "status": "FIX_APPLIED",
            "severity": "High",
            "re_reviewed_by": "",
            "re_review_date": "",
        }
    ]
    with testkit.raises(transition.TransitionRejected):
        transition.apply_transition(rows, "REV-001", "CLOSED", "agent_a", {})
    # row must remain unchanged after a rejected transition
    assert rows[0]["status"] == "FIX_APPLIED"


def test_apply_transition_stamps_reviewer_when_agent_b_closes():
    rows = [
        {
            "review_id": "REV-001",
            "status": "FIX_APPLIED",
            "severity": "High",
            "re_reviewed_by": "",
            "re_review_date": "",
        }
    ]
    transition.apply_transition(rows, "REV-001", "CLOSED", "agent_b", {})
    assert rows[0]["status"] == "CLOSED"
    assert rows[0]["re_reviewed_by"] == "agent_b"
    assert rows[0]["re_review_date"]
