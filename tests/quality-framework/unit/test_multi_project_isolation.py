"""Covers the S-priority improvement: reviews/ and traceability/ are
project-scoped, so two projects sharing one repo do not collide even if
they independently number REQ-001/REV-001/etc identically."""
from pathlib import Path

from qframework import REVIEW_CSV_COLUMNS, TRACEABILITY_CSV_COLUMNS, write_csv_strict
import check_coverage


def _make_project(root: Path, project: str, *, req_covered: bool, review_id_dup: bool):
    (root / "traceability").mkdir(parents=True, exist_ok=True)
    trace_path = root / "traceability" / f"{project}.csv"
    write_csv_strict(
        trace_path,
        TRACEABILITY_CSV_COLUMNS,
        [
            {
                "req_id": "REQ-001",
                "des_id": "DES-001" if req_covered else "",
                "rev_id": "",
                "test_id": "",
            }
        ],
    )

    reviews_dir = root / "reviews" / project
    reviews_dir.mkdir(parents=True, exist_ok=True)
    rows = [{c: "" for c in REVIEW_CSV_COLUMNS} for _ in range(2 if review_id_dup else 1)]
    for i, row in enumerate(rows):
        row.update(
            {
                "review_id": "REV-001",  # deliberately identical across projects
                "document": "sample.md",
                "severity": "Low",
                "status": "OPEN",
                "requires_human": "no",
                "common_or_specific": "specific",
                "category": "Other",
                "failure_scenario": "n/a",
            }
        )
    if review_id_dup:
        rows[1]["review_id"] = "REV-001"  # true duplicate WITHIN this project
    write_csv_strict(reviews_dir / "sample.review.csv", REVIEW_CSV_COLUMNS, rows)

    (root / "docs").mkdir(exist_ok=True)


def test_discover_projects_finds_all_traceability_files(tmp_path):
    _make_project(tmp_path, "project-a", req_covered=True, review_id_dup=False)
    _make_project(tmp_path, "project-b", req_covered=True, review_id_dup=False)

    assert check_coverage.discover_projects(tmp_path) == ["project-a", "project-b"]


def test_projects_with_identical_review_ids_do_not_collide(tmp_path):
    """Both projects use REV-001 independently. Neither one's coverage
    check should be affected by the other's numbering."""
    _make_project(tmp_path, "project-a", req_covered=True, review_id_dup=False)
    _make_project(tmp_path, "project-b", req_covered=True, review_id_dup=False)

    assert check_coverage.check_project(tmp_path, "project-a") is True
    assert check_coverage.check_project(tmp_path, "project-b") is True


def test_uncovered_req_in_one_project_does_not_fail_the_other(tmp_path):
    _make_project(tmp_path, "project-a", req_covered=False, review_id_dup=False)
    _make_project(tmp_path, "project-b", req_covered=True, review_id_dup=False)

    assert check_coverage.check_project(tmp_path, "project-a") is False
    assert check_coverage.check_project(tmp_path, "project-b") is True


def test_duplicate_review_id_detected_within_its_own_project_only(tmp_path):
    _make_project(tmp_path, "project-a", req_covered=True, review_id_dup=True)
    _make_project(tmp_path, "project-b", req_covered=True, review_id_dup=False)

    assert check_coverage.check_project(tmp_path, "project-a") is False
    assert check_coverage.check_project(tmp_path, "project-b") is True
