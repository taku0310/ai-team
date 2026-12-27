"""scripts/verification/find_assertions.py: lines with sweeping words, for the cross-document check."""
import io
from contextlib import redirect_stdout

import find_assertions


def _write(tmp_path, text, name="a.md"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return f


def test_line_with_two_words_is_listed_once(tmp_path):
    f = _write(tmp_path, "はじめの行\nこれは世界で唯一、最初の例だ\n")
    hits = find_assertions.find_assertions(f)
    assert hits == [(2, "これは世界で唯一、最初の例だ", ["唯一", "最初"])]


def test_lines_without_words_are_not_listed(tmp_path):
    f = _write(tmp_path, "ふつうの文\nもうひとつ\n")
    assert find_assertions.find_assertions(f) == []


def test_all_words_are_recognised(tmp_path):
    words = ["だけ", "唯一", "最初", "初めて", "最も", "最大", "最古", "世界一"]
    f = _write(tmp_path, "\n".join(f"{w}の行" for w in words) + "\n")
    hits = find_assertions.find_assertions(f)
    assert [h[0] for h in hits] == list(range(1, 9))
    assert [h[2] for h in hits] == [[w] for w in words]


def test_main_prints_path_line_and_words(tmp_path):
    f = _write(tmp_path, "x\n赤い旗はこの国だけ\n")
    out = io.StringIO()
    with redirect_stdout(out):
        code = find_assertions.main([str(f)])
    assert code == 0
    assert out.getvalue().strip() == f"{f}:2: [だけ] 赤い旗はこの国だけ"
