"""Terminal renderer and the self-contained HTML dashboard."""

from __future__ import annotations

import re
from pathlib import Path

from repo_radar.baseline import compare, snapshot
from repo_radar.htmlreport import build_html
from repo_radar.render import render_explain, render_scan
from repo_radar.scan import collect
from repo_radar.utils import Style, bar, display_width, human_size, pad, truncate
from tests.conftest import write


def test_render_scan_colourless_has_no_escape_codes(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    text = render_scan(result, colour=False)
    assert "\x1b[" not in text
    assert "REPO HEALTH" in text


def test_render_scan_with_colour_emits_ansi(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    text = render_scan(result, colour=True)
    assert "\x1b[" in text


def test_render_explain_lists_symbols(clean_repo: Path) -> None:
    from repo_radar.explain import explain_file

    exp = explain_file(clean_repo / "src/demo/math.py", clean_repo)
    text = render_explain(exp, colour=False)
    assert "PUBLIC API" in text
    assert "add" in text


def test_html_is_self_contained(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    html = build_html(result, top=5)
    assert html.startswith("<!doctype html>")
    assert "<svg" in html
    assert "<style>" in html
    assert "http://" not in html.replace("http://www.w3.org", "")
    assert "https://" not in html or "github.com/kele-tao" in html


def test_html_contains_measured_numbers(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    html = build_html(result)
    assert "%d" % result.total_files in html
    assert "GRADE " + result.grade in html


def test_html_escapes_untrusted_names(tmp_path: Path) -> None:
    write(tmp_path, "evil.py", "eval(payload)\n")
    write(tmp_path, "a&b.py", "eval(payload)\n")
    result = collect(tmp_path, with_git=False)
    html = build_html(result)
    assert "a&amp;b.py" in html
    assert "a&b.py" not in html


def test_html_is_deterministic_for_the_same_scan(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    first = build_html(result, top=3)
    second = build_html(result, top=3)
    first_body = re.sub(r"<footer>.*</footer>", "", first, flags=re.S)
    second_body = re.sub(r"<footer>.*</footer>", "", second, flags=re.S)
    assert first_body == second_body


def test_bar_and_human_size_helpers() -> None:
    assert bar(0, 10) == "\u2591" * 10
    assert bar(100, 10) == "\u2588" * 10
    assert human_size(2048) == "2.0 KB"
    assert human_size(999) == "999 B"


def test_display_width_handles_cjk() -> None:
    assert display_width("abc") == 3
    assert display_width("中文") == 4
    assert pad("中文", 6) == "中文  "
    assert truncate("abcdef", 4).endswith("…")


def test_style_disabled_is_plain_text() -> None:
    style = Style(False)
    assert style.red("x") == "x"
    assert style.bold("x") == "x"
    enabled = Style(True)
    assert "\x1b[" in enabled.red("x")


def test_render_scan_sections_carry_markers(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    text = render_scan(result, colour=False)
    for title in ("REPO HEALTH", "FINDINGS", "CODEBASE"):
        assert "\u25b8 " + title in text
    assert "weight 30%" in text
    assert "\u2192" in text or "HISTORY" not in text


def test_render_scan_with_diff_shows_score_movement(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, snapshot(result), label="base.json")
    text = render_scan(result, colour=False, diff=diff)
    assert "BASELINE" in text
    assert "base.json" in text
    assert "= 0.0" in text
    assert "+0 new" in text
    assert "sub-scores   unchanged" in text


def test_render_scan_diff_marks_resolved_findings(tmp_path: Path) -> None:
    write(tmp_path, "leak.py", 'API_TOKEN = "abcdef1234567890"\n')
    before = collect(tmp_path, with_git=False)
    (tmp_path / "leak.py").unlink()
    after = collect(tmp_path, with_git=False)
    text = render_scan(after, colour=False, diff=compare(after, snapshot(before)))
    assert "RESOLVED" in text
    assert "RR001" in text
    assert "\u25b2" in text


def test_render_scan_diff_marks_new_findings(clean_repo: Path) -> None:
    before = collect(clean_repo, with_git=False)
    write(clean_repo, "src/demo/leak.py", 'API_TOKEN = "abcdef1234567890"\n')
    after = collect(clean_repo, with_git=False)
    text = render_scan(after, colour=False, diff=compare(after, snapshot(before)))
    assert "NEW" in text
    assert "RR001" in text
    assert "\u25bc" in text


def test_html_is_interactive(tmp_path: Path) -> None:
    write(tmp_path, "leak.py", 'API_TOKEN = "abcdef1234567890"\n')
    result = collect(tmp_path, with_git=False)
    page = build_html(result)
    assert "<script>" in page
    assert 'id="theme-toggle"' in page
    assert 'data-filter="high"' in page
    assert 'id="finding-search"' in page
    assert 'id="findings-count"' in page


def test_html_embeds_the_baseline_panel(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    diff = compare(result, snapshot(result), label="base.json")
    page = build_html(result, diff=diff)
    assert 'id="baseline"' in page
    assert "versus baseline" in page
    assert "base.json" in page
    assert "diff-delta flat" in page


def test_html_has_no_external_resources(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    page = build_html(result)
    assert "<link" not in page
    assert "<img" not in page
    assert "src=\"http" not in page
    assert "github.com/kele-tao" in page


def test_html_lists_fixes_of_the_most_frequent_rules(tmp_path: Path) -> None:
    write(tmp_path, "leak.py", 'API_TOKEN = "abcdef1234567890"\n')
    result = collect(tmp_path, with_git=False)
    page = build_html(result, top=10)
    assert "Most frequent rules" in page
    assert "how to fix" in page
    assert "rotate the leaked secret" in page


def test_html_reports_a_clean_scan(clean_repo: Path) -> None:
    result = collect(clean_repo, with_git=False)
    page = build_html(result)
    assert "No findings: this scan came back clean." in page
    assert 'id="findings-table"' not in page
