"""scripts/verification/check_record.py: the /verify record (one Markdown table)."""
import io
from contextlib import redirect_stdout

import check_record
from check_record import RecordError, parse_record

HEADER = "| 対象 | 状態 | 照合で直したこと | 人に見てほしい点 |\n|---|---|---|---|\n"


def _record(*rows, before="# x の照合（2026-12-15）\n\n", after=""):
    body = "".join(f"| {t} | {s} | {f} | {h} |\n" for t, s, f, h in rows)
    return before + HEADER + body + after


def _main(tmp_path, text, *args):
    f = tmp_path / "rec.md"
    f.write_text(text, encoding="utf-8", newline="")
    out = io.StringIO()
    with redirect_stdout(out):
        code = check_record.main([str(f), *args])
    return code, out.getvalue()


def _raises(text):
    try:
        parse_record(text)
    except RecordError:
        return True
    return False


def test_all_confirmed_returns_0(tmp_path):
    text = _record(("a.md", "確認済み（2026-12-15）", "", ""), ("b.md", "確認済み（2026-12-14）", "x", ""))
    assert _main(tmp_path, text)[0] == 0


def test_unconfirmed_returns_1_and_lists_targets(tmp_path):
    text = _record(("a.md", "確認済み（2026-12-15）", "", ""), ("pending.md", "未確認", "", "y"))
    code, out = _main(tmp_path, text)
    assert code == 1
    assert "pending.md" in out and "a.md" not in out.replace("pending.md", "")


def test_format_only_ignores_unconfirmed(tmp_path):
    text = _record(("pending.md", "未確認", "", ""))
    assert _main(tmp_path, text, "--format-only")[0] == 0


def test_halfwidth_parentheses_accepted():
    rows = parse_record(_record(("a.md", "確認済み(2026-12-15)", "", "")))
    assert rows[0].confirmed is True and rows[0].target == "a.md"


def test_wrong_header_is_format_error(tmp_path):
    text = "| 対象 | 状態 | 直したこと | 見てほしい点 |\n|---|---|---|---|\n| a | 未確認 | | |\n"
    assert _raises(text)
    assert _main(tmp_path, text)[0] == 2


def test_no_table_or_no_rows_is_format_error():
    assert _raises("# 照合\n\n表はまだない\n")
    assert _raises(_record())
    assert _raises("")


def test_invalid_date_is_format_error():
    assert _raises(_record(("a.md", "確認済み（2026-13-01）", "", "")))


def test_unknown_status_is_format_error():
    assert _raises(_record(("a.md", "OK", "", "")))


def test_escaped_pipe_stays_in_cell():
    rows = parse_record(_record(("a.md", "未確認", r"a \| b を直した", "")))
    assert len(rows) == 1 and rows[0].target == "a.md" and rows[0].status == "未確認"


def test_crlf_and_trailing_spaces():
    text = _record(("a.md", "確認済み（2026-12-15）", "", "")).replace("|\n", "|   \r\n")
    rows = parse_record(text)
    assert [r.target for r in rows] == ["a.md"] and rows[0].confirmed


def test_duplicate_target_is_format_error():
    assert _raises(_record(("a.md", "未確認", "", ""), ("a.md", "未確認", "", "")))


def test_text_outside_table_is_ignored():
    text = _record(("a.md", "未確認", "", ""), after="\n## 照合のやり方\n\n2回照合した。| を含む文。\n")
    assert [r.target for r in parse_record(text)] == ["a.md"]


def test_missing_file_returns_2(tmp_path):
    out = io.StringIO()
    with redirect_stdout(out):
        assert check_record.main([str(tmp_path / "none.md")]) == 2
