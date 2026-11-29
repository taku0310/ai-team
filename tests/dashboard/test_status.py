import collect

VALID = """project: サンプル
updated: 2026-11-29
goals:
  - id: G1
    title: 12月のデモで、IO 制御が遅れずに動くところを見せる
    due: 2026-12-20
risks:
  - id: R1
    goal: G1
    title: 通信速度が遅く、IO 制御に支障が出て、デモが成立しないおそれ
    impact: 高          # 高 / 中 / 低
    likelihood: 中      # 高 / 中 / 低
    countermeasure: 周期を測り、遅い場合は通信の方式を見直す
    status: 対策中      # 監視中 / 対策中 / 解消
    updated: 2026-11-29
"""


def _write(tmp_path, text):
    p = tmp_path / "status.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_load_status_valid(tmp_path):
    data, warnings = collect.load_status(_write(tmp_path, VALID))
    assert data.exists is True
    assert data.project == "サンプル"
    assert data.goals[0].id == "G1"
    assert data.goals[0].due == "2026-12-20"
    assert data.risks[0].impact == "高"
    assert data.risks[0].goal == "G1"
    assert warnings == []


def test_load_status_unknown_goal_and_bad_values(tmp_path):
    text = """goals:
  - id: G1
    title: 目的
risks:
  - id: R1
    goal: G9
    title: t
    impact: 特大
    likelihood: 中
    countermeasure: c
    status: 完了
"""
    _, warnings = collect.load_status(_write(tmp_path, text))
    assert len(warnings) == 3
    assert all("R1" in w for w in warnings)


def test_load_status_empty_and_missing(tmp_path):
    data, warnings = collect.load_status(tmp_path / "nope.yaml")
    assert data.exists is False
    assert data.goals == [] and data.risks == []
    assert warnings == []
    data, warnings = collect.load_status(_write(tmp_path, "goals:\nrisks: []\n"))
    assert data.exists is True
    assert data.goals == [] and data.risks == []
    assert warnings == []


def test_load_status_unparseable(tmp_path):
    data, warnings = collect.load_status(_write(tmp_path, "goals: [a, b]\n"))
    assert data.exists is True
    assert data.goals == []
    assert len(warnings) == 1


def test_load_status_missing_required_fields(tmp_path):
    text = "goals:\n  - title: 目的\nrisks:\n  - id: R1\n    title: t\n"
    _, warnings = collect.load_status(_write(tmp_path, text))
    assert any("goals" in w or "目的" in w for w in warnings)
    assert any("R1" in w and "goal" in w for w in warnings)


def test_invalid_goal_due_warns(tmp_path):
    text = "goals:\n  - id: G1\n    title: t\n    due: 来月末\n"
    data, warnings = collect.load_status(_write(tmp_path, text))
    assert "G1: 期限 due の書き方が読めません（YYYY-MM-DD）" in warnings
    assert len(data.goals) == 1


def test_duplicate_goal_and_risk_ids_warn_once(tmp_path):
    risk = ("  - id: R1\n    goal: G1\n    title: t\n    impact: 高\n"
            "    likelihood: 中\n    status: 監視中\n")
    text = ("goals:\n  - id: G1\n    title: a\n  - id: G1\n    title: b\n  - id: G1\n    title: c\n"
            "risks:\n" + risk * 3)
    _, warnings = collect.load_status(_write(tmp_path, text))
    assert sum("G1" in w and "重複" in w for w in warnings) == 1
    assert sum("R1" in w and "重複" in w for w in warnings) == 1
