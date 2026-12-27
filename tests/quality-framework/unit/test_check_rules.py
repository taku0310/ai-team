from pathlib import Path

import check_rules

REPO_ROOT = Path(__file__).resolve().parents[3]

GOOD = {
    "id": "QR-REL-01",
    "area": "code",
    "rule": "外部への呼び出し（通信、ファイル、DB）には必ずタイムアウトを付ける。",
    "check": "ai",
    "basis": "ISO/IEC 25010（信頼性）",
}


def _rule(**over):
    r = dict(GOOD)
    r.update(over)
    return {k: v for k, v in r.items() if v is not None}


def test_valid_rule_has_no_errors():
    assert check_rules.rule_errors([_rule()]) == []


def test_missing_field():
    errors = check_rules.rule_errors([_rule(basis=None)])
    assert len(errors) == 1
    assert "basis" in errors[0]


def test_bad_id_and_duplicate():
    assert len(check_rules.rule_errors([_rule(id="QR-XYZ-01")])) == 1
    errors = check_rules.rule_errors([_rule(), _rule()])
    assert len(errors) == 1
    assert "QR-REL-01" in errors[0]


def test_bad_area_and_check():
    assert len(check_rules.rule_errors([_rule(area="docs", check="auto")])) == 2


def test_vague_word():
    errors = check_rules.rule_errors([_rule(rule="エラーを適切に処理する。")])
    assert len(errors) == 1
    assert "適切に" in errors[0]


def test_main_reports_unreadable_rules(tmp_path):
    bad = tmp_path / "rules.yaml"
    bad.write_text("rules: [a, b]\n", encoding="utf-8")
    assert check_rules.main(["--rules", str(bad)]) == 1


def test_shipped_rules_are_valid():
    rules = check_rules.load_rules(REPO_ROOT / ".claude" / "skills" / "quality-rules" / "rules.yaml")
    assert check_rules.rule_errors(rules) == []
    assert len(rules) >= 40
    prefixes = {r["id"].split("-")[1] for r in rules}
    for p in ["FUN", "REL", "SEC", "PRF", "MNT", "OPS", "USE", "REV", "TST"]:
        assert p in prefixes, p


def test_fallback_only_for_machine_rules():
    assert check_rules.rule_errors([_rule(check="machine", fallback="ai")]) == []
    assert len(check_rules.rule_errors([_rule(check="ai", fallback="ai")])) == 1
    assert len(check_rules.rule_errors([_rule(check="machine", fallback="lint")])) == 1


def test_shipped_lint_gap_rules_fall_back_to_ai():
    rules = {r["id"]: r for r in check_rules.load_rules(
        REPO_ROOT / ".claude" / "skills" / "quality-rules" / "rules.yaml")}
    for rid in ["QR-REL-03", "QR-SEC-03"]:
        assert rules[rid]["check"] == "machine"
        assert rules[rid]["fallback"] == "ai", rid
