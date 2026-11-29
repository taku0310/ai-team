"""scripts/setup/protect_main.sh: the protection it sends must match the CI job it requires."""
import json
import re
import subprocess

from conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "setup" / "protect_main.sh"


def _payload():
    text = SCRIPT.read_text(encoding="utf-8")
    m = re.search(r"<<'JSON'\n(.*?)\nJSON\n", text, re.S)
    assert m, "protection payload heredoc not found"
    return json.loads(m.group(1))


def test_script_is_valid_bash():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


def test_payload_rules():
    p = _payload()
    assert p["enforce_admins"] is True
    assert p["allow_force_pushes"] is False and p["allow_deletions"] is False
    assert p["required_pull_request_reviews"]["required_approving_review_count"] == 0


def test_required_checks_are_ci_jobs():
    ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    jobs = set(re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", ci, re.M))
    checks = _payload()["required_status_checks"]["checks"]
    assert checks
    for name in (c["context"] for c in checks):
        assert name in jobs, name
