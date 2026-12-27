import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"

for p in [
    SCRIPTS,
    SCRIPTS / "review-management",
    SCRIPTS / "quality-gate",
    SCRIPTS / "traceability",
    SCRIPTS / "verification",
    SCRIPTS / "status",
    SCRIPTS / "quality",
]:
    sys.path.insert(0, str(p))
