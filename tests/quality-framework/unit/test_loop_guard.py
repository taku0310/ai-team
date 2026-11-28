"""Covers scenario Test 8 (max_iterations reached) and the recurrence /
new-Critical-High-streak guards from docs/ai-design-review-framework.md §1.3."""
import loop_guard


def test_max_iterations_reached_blocks():
    reason = loop_guard.check_max_iterations(current_iteration=5, max_iterations=5)
    assert reason is not None
    assert "max_iterations" in reason


def test_below_max_iterations_does_not_block():
    reason = loop_guard.check_max_iterations(current_iteration=2, max_iterations=5)
    assert reason is None


def test_recurrence_threshold_triggers():
    log = [
        {"iteration": "1", "event": "REOPENED", "review_id": "REV-001", "section": "§6", "severity": "Critical"},
        {"iteration": "2", "event": "REOPENED", "review_id": "REV-001", "section": "§6", "severity": "Critical"},
    ]
    problems = loop_guard.check_recurrence(log, threshold=2)
    assert len(problems) == 1
    assert "REV-001" in problems[0]


def test_recurrence_below_threshold_does_not_trigger():
    log = [
        {"iteration": "1", "event": "REOPENED", "review_id": "REV-001", "section": "§6", "severity": "Critical"},
    ]
    assert loop_guard.check_recurrence(log, threshold=2) == []


def test_new_critical_high_consecutive_streak_triggers():
    log = [
        {"iteration": str(i), "event": "NEW_CRITICAL_HIGH", "review_id": f"REV-{i:03d}", "section": "§10", "severity": "Critical"}
        for i in (1, 2, 3)
    ]
    problems = loop_guard.check_new_critical_high_streak(log, threshold=3)
    assert len(problems) == 1
    assert "§10" in problems[0]


def test_new_critical_high_non_consecutive_does_not_trigger():
    log = [
        {"iteration": "1", "event": "NEW_CRITICAL_HIGH", "review_id": "REV-001", "section": "§10", "severity": "Critical"},
        {"iteration": "3", "event": "NEW_CRITICAL_HIGH", "review_id": "REV-002", "section": "§10", "severity": "Critical"},
    ]
    # iterations 1 and 3 are not consecutive -> longest run is 1
    assert loop_guard.check_new_critical_high_streak(log, threshold=2) == []


def test_different_sections_do_not_combine_into_a_streak():
    log = [
        {"iteration": "1", "event": "NEW_CRITICAL_HIGH", "review_id": "REV-001", "section": "§6", "severity": "Critical"},
        {"iteration": "2", "event": "NEW_CRITICAL_HIGH", "review_id": "REV-002", "section": "§9", "severity": "Critical"},
    ]
    assert loop_guard.check_new_critical_high_streak(log, threshold=2) == []
