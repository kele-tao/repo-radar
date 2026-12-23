"""Baseline snapshots: compare two scans and explain how the score moved.

A baseline is the JSON written by ``scan --save-baseline FILE``. It stores the
score, the sub-scores and every finding, so a later scan can say which findings
are new, which were fixed and which sub-score moved the number. The JSON written
by ``scan --json`` is accepted too (its findings list may be truncated).
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .findings import Finding
from .scan import ScanResult
from .scoring import SCORE_WEIGHTS, grade_for
from .utils import write_text

SCHEMA = "repo-radar-baseline/1"


class BaselineError(ValueError):
    """Raised when a baseline file is missing, unreadable or the wrong shape."""


@dataclass
class BaselineDiff:
    """Score and finding movement between a baseline and the current scan."""

    label: str
    score_before: float
    score_after: float
    grade_before: str
    grade_after: str
    sub_scores_before: dict[str, float] = field(default_factory=dict)
    sub_scores_after: dict[str, float] = field(default_factory=dict)
    added: list[Finding] = field(default_factory=list)
    resolved: list[Finding] = field(default_factory=list)
    unchanged: int = 0

    @property
    def delta(self) -> float:
        """Score movement; positive means the repository improved."""
        return round(self.score_after - self.score_before, 1)

    def sub_deltas(self) -> dict[str, float]:
        """Movement per sub-score, in SCORE_WEIGHTS order."""
        return {
            name: round(self.sub_scores_after.get(name, 0.0)
                        - self.sub_scores_before.get(name, 0.0), 1)
            for name in SCORE_WEIGHTS
        }

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "score_before": round(self.score_before, 1),
            "score_after": round(self.score_after, 1),
            "delta": self.delta,
            "grade_before": self.grade_before,
            "grade_after": self.grade_after,
            "sub_scores_before": {k: round(v, 1) for k, v in self.sub_scores_before.items()},
            "sub_scores_after": {k: round(v, 1) for k, v in self.sub_scores_after.items()},
            "sub_deltas": self.sub_deltas(),
            "added": [f.as_dict() for f in self.added],
            "resolved": [f.as_dict() for f in self.resolved],
            "unchanged": self.unchanged,
        }


def snapshot(result: ScanResult) -> dict:
    """The baseline document for one scan: score, sub-scores and every finding."""
    return {
        "schema": SCHEMA,
        "root": result.display_root or str(result.root),
        "score": result.score,
        "grade": result.grade,
        "sub_scores": {k: round(v, 1) for k, v in result.scores.items()},
        "finding_totals": result.severity,
        "findings": [f.as_dict() for f in result.findings],
    }


def write_baseline(result: ScanResult, path: Path) -> int:
    """Write the baseline document and return its size in bytes."""
    payload = json.dumps(snapshot(result), indent=2) + "\n"
    write_text(path, payload)
    return len(payload.encode("utf-8"))


def load_baseline(path: Path) -> dict:
    """Read and validate a baseline document. Raises BaselineError with a usable message."""
    if not path.is_file():
        raise BaselineError("baseline file not found: " + str(path))
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BaselineError("cannot read baseline " + str(path) + ": " + str(exc)) from exc
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BaselineError("baseline is not valid JSON (" + str(path) + "): " + exc.msg) from exc
    if not isinstance(document, dict):
        raise BaselineError("baseline must be a JSON object: " + str(path))
    score = document.get("score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise BaselineError("baseline has no numeric 'score' field: " + str(path))
    if not isinstance(document.get("sub_scores"), dict):
        raise BaselineError("baseline has no 'sub_scores' object: " + str(path))
    if "findings" in document and not isinstance(document["findings"], list):
        raise BaselineError("baseline 'findings' must be a list: " + str(path))
    return document


def _as_finding(item: dict) -> Finding:
    """Rebuild a Finding from the dict shape used by both --json and baselines."""
    line = item.get("line")
    return Finding(
        rule=str(item.get("rule", "")),
        severity=str(item.get("severity", "info")),
        title=str(item.get("title", "")),
        detail=str(item.get("detail", "")),
        path=item.get("file") or item.get("path") or None,
        line=line if isinstance(line, int) else None,
        fix=str(item.get("fix", "")),
    )


def _key(finding: Finding) -> tuple[str, str, str]:
    """Identity of a finding across scans: rule, file and title (line drift ignored)."""
    return (finding.rule, finding.path or "", finding.title)


def _number(value, default: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def compare(result: ScanResult, baseline: dict, label: str = "baseline") -> BaselineDiff:
    """Compare the current scan with a baseline document.

    Findings are matched as multisets on (rule, file, title). Matching on the
    triple rather than the exact line keeps a diff readable when code moved but
    the problem did not change.
    """
    before_by_key: dict[tuple[str, str, str], Finding] = {}
    before_counts: Counter[tuple[str, str, str]] = Counter()
    for item in baseline.get("findings") or []:
        if not isinstance(item, dict):
            continue
        finding = _as_finding(item)
        key = _key(finding)
        before_counts[key] += 1
        before_by_key.setdefault(key, finding)

    after_by_key: dict[tuple[str, str, str], Finding] = {}
    after_counts: Counter[tuple[str, str, str]] = Counter()
    for finding in result.findings:
        key = _key(finding)
        after_counts[key] += 1
        after_by_key.setdefault(key, finding)

    added: list[Finding] = []
    resolved: list[Finding] = []
    unchanged = 0
    for key, count in sorted(after_counts.items()):
        extra = count - before_counts.get(key, 0)
        if extra > 0:
            added.extend([after_by_key[key]] * extra)
        else:
            unchanged += count
    for key, count in sorted(before_counts.items()):
        extra = count - after_counts.get(key, 0)
        if extra > 0:
            resolved.extend([before_by_key[key]] * extra)
    added.sort(key=Finding.sort_key)
    resolved.sort(key=Finding.sort_key)

    score_before = _number(baseline.get("score"))
    raw_subs = baseline.get("sub_scores") or {}
    sub_before = {name: _number(raw_subs.get(name)) for name in SCORE_WEIGHTS}
    grade_before = baseline.get("grade")
    if not isinstance(grade_before, str) or not grade_before:
        grade_before = grade_for(score_before)

    return BaselineDiff(
        label=label,
        score_before=score_before,
        score_after=result.score,
        grade_before=grade_before,
        grade_after=result.grade,
        sub_scores_before=sub_before,
        sub_scores_after=dict(result.scores),
        added=added,
        resolved=resolved,
        unchanged=unchanged,
    )
