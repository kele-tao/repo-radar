"""Baseline snapshots: the snapshot format, validation and the score/finding diff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from repo_radar.baseline import BaselineError, compare, load_baseline, snapshot, write_baseline
from repo_radar.scan import collect
from tests.conftest import write


def test_snapshot_holds_score_subscores_and_every_finding(risky_repo: Path) -> None:
    result = collect(risky_repo, with_git=False)
    document = snapshot(result)
    assert document["schema"] == "repo-radar-baseline/1"
    assert document["score"] == result.score
    assert document["grade"] == result.grade
    assert set(document["sub_scores"]) == set(result.scores)
    assert len(document["findings"]) == len(result.findings)
    assert {"rule", "severity", "title", "file", "line"} <= set(document["findings"][0])


def test_write_and_load_baseline_roundtrip(tmp_path: Path, clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    target = tmp_path / "nested" / "baseline.json"
    size = write_baseline(result, target)
    assert target.is_file() and size > 100
    assert json.loads(target.read_text(encoding="utf-8"))["score"] == result.score
    document = load_baseline(target)
    assert document["grade"] == result.grade


def test_compare_with_itself_reports_no_movement(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, snapshot(result))
    assert diff.delta == 0.0
    assert diff.added == []
    assert diff.resolved == []
    assert diff.unchanged == len(result.findings)
    assert diff.grade_before == result.grade
    assert diff.sub_deltas()["risk"] == 0.0


def test_compare_reports_new_findings_and_risk_drop(clean_repo: Path) -> None:
    before = collect(clean_repo, with_git=False)
    write(clean_repo, "src/demo/leak.py",
          'API_TOKEN = "abcdef1234567890"\n\n\ndef run(user_input):\n    eval(user_input)\n')
    after = collect(clean_repo, with_git=False)
    diff = compare(after, snapshot(before))
    assert {"RR001", "RR002"} <= {finding.rule for finding in diff.added}
    assert diff.resolved == []
    assert diff.delta < 0
    assert diff.sub_deltas()["risk"] < 0


def test_compare_reports_resolved_findings(tmp_path: Path) -> None:
    write(tmp_path, "leak.py", 'API_TOKEN = "abcdef1234567890"\n')
    before = collect(tmp_path, with_git=False)
    (tmp_path / "leak.py").unlink()
    after = collect(tmp_path, with_git=False)
    diff = compare(after, snapshot(before))
    assert [finding.rule for finding in diff.resolved] == ["RR001"]
    assert diff.added == []
    assert diff.delta > 0


def test_compare_ignores_line_drift(tmp_path: Path) -> None:
    write(tmp_path, "app.py", 'API_TOKEN = "abcdef1234567890"\n')
    before = collect(tmp_path, with_git=False)
    write(tmp_path, "app.py", "\n\n\n" + 'API_TOKEN = "abcdef1234567890"\n')
    after = collect(tmp_path, with_git=False)
    diff = compare(after, snapshot(before))
    assert diff.added == []
    assert diff.resolved == []


def test_compare_accepts_a_plain_scan_json_payload(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, result.as_dict())
    assert diff.score_before == pytest.approx(result.score)
    assert diff.grade_before == result.grade
    assert diff.added == []


def test_compare_survives_a_baseline_without_findings(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, {"score": 90.0, "sub_scores": {"risk": 95.0}})
    assert diff.grade_before == "A"
    assert diff.sub_scores_before["risk"] == 95.0
    assert diff.sub_scores_before["docs"] == 0.0


def test_compare_dict_shape_and_label(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, snapshot(result), label="base.json")
    payload = diff.as_dict()
    assert payload["label"] == "base.json"
    assert payload["delta"] == 0.0
    assert set(payload["sub_deltas"]) == set(result.scores)
    assert payload["added"] == [] and payload["resolved"] == []


@pytest.mark.parametrize("text, fragment", [
    ("not json", "not valid JSON"),
    ("[]", "JSON object"),
    ('{"sub_scores": {}}', "score"),
    ('{"score": true, "sub_scores": {}}', "score"),
    ('{"score": 50}', "sub_scores"),
    ('{"score": 50, "sub_scores": {}, "findings": "no"}', "findings"),
])
def test_load_baseline_rejects_bad_documents(tmp_path: Path, text: str, fragment: str) -> None:
    path = tmp_path / "bad.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(BaselineError) as info:
        load_baseline(path)
    assert fragment in str(info.value)


def test_load_baseline_missing_file_is_friendly(tmp_path: Path) -> None:
    with pytest.raises(BaselineError, match="baseline file not found"):
        load_baseline(tmp_path / "absent.json")
