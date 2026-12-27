import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "ci"))
import validate_configs  # noqa: E402

GOOD = {"targets": ["可用性 99.9%（月）"],
        "layers": {"order": ["application", "driver"],
                   "paths": {"application": ["src/app"], "driver": ["src/driver"]}},
        "import_roots": ["src"]}


def _q(**over):
    q = {"targets": GOOD["targets"], "layers": {"order": list(GOOD["layers"]["order"]),
                                                  "paths": dict(GOOD["layers"]["paths"])},
         "import_roots": ["src"]}
    for k, v in over.items():
        if k in ("order", "paths"):
            q["layers"][k] = v
        else:
            q[k] = v
    return q


def test_quality_config_errors():
    assert validate_configs._quality_errors("p.yaml", _q()) == []
    assert len(validate_configs._quality_errors("p.yaml", _q(order="application"))) == 1
    assert len(validate_configs._quality_errors(
        "p.yaml", _q(paths={"application": ["src/app"], "ui": ["src/ui"]}))) == 1
    assert len(validate_configs._quality_errors(
        "p.yaml", _q(paths={"application": "src/app", "driver": ["src/driver"]}))) == 1
    assert len(validate_configs._quality_errors("p.yaml", _q(import_roots="src"))) == 1


def test_quality_paths_must_be_inside_repo():
    for bad in ["/src/app", "../app", "src/../../x"]:
        errors = validate_configs._quality_errors(
            "p.yaml", _q(paths={"application": [bad], "driver": ["src/driver"]}))
        assert len(errors) == 1, bad
    assert validate_configs._quality_errors(
        "p.yaml", _q(paths={"application": ["./src/app/"], "driver": ["src/driver"]})) == []


def test_dot_path_is_rejected():
    assert len(validate_configs._quality_errors(
        "p.yaml", _q(paths={"application": ["."], "driver": ["src/driver"]}))) == 1
