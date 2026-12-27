from pathlib import Path

import check_layers

PATHS = {"application": ["src/app"], "control": ["src/control"], "driver": ["src/driver"]}
QUALITY = {"layers": {"order": ["application", "control", "driver"], "paths": PATHS},
           "import_roots": ["src"]}


def _write(root: Path, rel: str, text: str = "") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_layer_of_matches_on_path_boundaries():
    assert check_layers.layer_of("src/application/x.py", PATHS) is None
    assert check_layers.layer_of("src/app/x.py", PATHS) == "application"


def test_find_imports_ignores_comments(tmp_path):
    assert check_layers.find_imports(Path("a.py"), "# import x\n") == []
    assert check_layers.find_imports(Path("a.ts"), "// import y from '../app/a'\n") == []


def test_python_upward_import_is_violation(tmp_path):
    _write(tmp_path, "src/app/__init__.py")
    _write(tmp_path, "src/app/a.py")
    _write(tmp_path, "src/driver/d.py", "from app import a\n")
    v = check_layers.violations(tmp_path, QUALITY)
    assert len(v) == 1
    assert "driver が application を使っている" in v[0]
    assert v[0].startswith("src/driver/d.py:1:")


def test_python_relative_and_downward_ok(tmp_path):
    _write(tmp_path, "src/driver/__init__.py")
    _write(tmp_path, "src/driver/d.py")
    _write(tmp_path, "src/control/c.py")
    _write(tmp_path, "src/app/a.py", "from ..driver import d\nimport control.c\n")
    assert check_layers.violations(tmp_path, QUALITY) == []


def test_resolve_js_specifier_to_ts_file(tmp_path):
    target = _write(tmp_path, "src/app/a.ts")
    src = _write(tmp_path, "src/control/c.ts")
    assert check_layers.resolve(src, "js", "../app/a.js", tmp_path, []) == target


def test_js_index_and_upward(tmp_path):
    _write(tmp_path, "src/app/index.ts")
    _write(tmp_path, "src/driver/d.ts", "import { x } from '../app'\nimport fs from 'fs'\n")
    v = check_layers.violations(tmp_path, QUALITY)
    assert len(v) == 1
    assert "driver が application を使っている" in v[0]


def test_c_include(tmp_path):
    _write(tmp_path, "src/app/a.h")
    _write(tmp_path, "src/driver/d.c", '#include "../app/a.h"\n#include <stdio.h>\n')
    v = check_layers.violations(tmp_path, QUALITY)
    assert len(v) == 1
    assert "src/driver/d.c:1:" in v[0]


def test_no_layers_config_is_ok(tmp_path):
    assert check_layers.main(["--root", str(tmp_path)]) == 0
    _write(tmp_path, "config/projects/p.yaml", "project: p\nquality:\n  targets:\n    - 可用性 99.9%（月）\n")
    assert check_layers.main(["--root", str(tmp_path)]) == 0


def test_main_reports_violation(tmp_path):
    _write(tmp_path, "config/projects/p.yaml",
           "project: p\nquality:\n  layers:\n    order:\n      - application\n      - driver\n"
           "    paths:\n      application:\n        - src/app\n      driver:\n        - src/driver\n")
    _write(tmp_path, "src/app/a.h")
    _write(tmp_path, "src/driver/d.c", '#include "../app/a.h"\n')
    assert check_layers.main(["--root", str(tmp_path)]) == 1


def test_js_multiline_import_and_call(tmp_path):
    _write(tmp_path, "src/app/a.ts")
    _write(tmp_path, "src/driver/d.ts",
           "import {\n  x,\n  y,\n} from '../app/a'\nconst m = import(\n  '../app/a'\n)\n")
    v = check_layers.violations(tmp_path, QUALITY)
    assert [line.split(":")[1] for line in v] == ["1", "5"]


def test_dot_slash_and_trailing_slash_paths(tmp_path):
    q = {"layers": {"order": ["application", "driver"],
                    "paths": {"application": ["./src/app"], "driver": ["src/driver/"]}}}
    _write(tmp_path, "src/app/a.h")
    _write(tmp_path, "src/driver/d.c", '#include "../app/a.h"\n')
    assert len(check_layers.violations(tmp_path, q)) == 1


def test_absolute_or_parent_paths_are_rejected(tmp_path):
    q = {"layers": {"order": ["application", "driver"],
                    "paths": {"application": ["/src/app"], "driver": ["../driver"]}}}
    v = check_layers.violations(tmp_path, q)
    assert len(v) == 2
    assert all("リポジトリの中の相対パス" in line for line in v)
