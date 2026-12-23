"""Terminal renderer for the scan and explain commands.

The renderer is pure: it takes a ScanResult (plus an optional BaselineDiff) and
returns a string. Numeric output is stable across runs, so the README transcript
and the screenshot agree.
"""

from __future__ import annotations

from collections.abc import Callable

from .baseline import BaselineDiff
from .explain import Explanation
from .findings import Finding
from .scan import ScanResult
from .scoring import SCORE_WEIGHTS
from .utils import Style, bar, display_width, human_int, human_size, pad, pct, truncate

WIDTH = 74

SEVERITY_TONE = {"high": "red", "medium": "yellow", "low": "cyan", "info": "dim"}
SEVERITY_GLYPH = {"high": "●", "medium": "●", "low": "●", "info": "○"}

# Tone per language: the share bar keeps each language's identity colour.
LANG_TONE = {
    "Python": "green", "TypeScript": "blue", "JavaScript": "yellow", "Go": "cyan",
    "Rust": "red", "C": "magenta", "C++": "magenta", "C#": "magenta", "Java": "magenta",
    "Ruby": "red", "PHP": "magenta", "HTML": "red", "CSS": "blue", "SCSS": "blue",
    "Shell": "yellow", "YAML": "yellow", "JSON": "cyan", "TOML": "blue",
    "Markdown": "dim", "Docker": "cyan", "SQL": "magenta",
}


def _section(style: Style, title: str, tone: str = "cyan") -> str:
    """A section header: coloured marker, bold title, dim rule to the right edge."""
    marker = getattr(style, tone)("▸")
    trail = "─" * max(0, WIDTH - display_width(title) - 3)
    return marker + " " + style.bold(title) + " " + style.dim(trail)


def _band(style: Style, value: float) -> Callable[[str], str]:
    """Colour callable for a 0-100 value: green, then yellow, then red."""
    if value >= 80:
        return style.green
    if value >= 60:
        return style.yellow
    return style.red


def _tone(style: Style, severity: str) -> Callable[[str], str]:
    return getattr(style, SEVERITY_TONE.get(severity, "dim"))


def _verdict(result: ScanResult) -> str:
    sev = result.severity
    if result.score >= 90:
        base = "Production-ready. Nothing here would block a first PR."
    elif result.score >= 80:
        base = "Healthy. A couple of small fixes and it is production-ready."
    elif result.score >= 70:
        base = "Usable but under-documented. Fix the top findings below."
    elif result.score >= 60:
        base = "Fragile: a new contributor will need a guide."
    else:
        base = "Risky. The top findings should be fixed before adding features."
    if sev["high"]:
        base += " %d high-severity finding%s." % (sev["high"], "" if sev["high"] == 1 else "s")
    return base


def render_scan(result: ScanResult, top: int = 10, show_git: bool = True,
                colour: bool = True, diff: BaselineDiff | None = None) -> str:
    """Render the full terminal report for a scan."""
    style = Style(colour)
    out: list[str] = []
    eco = result.ecosystem
    shown = result.display_root or str(result.root)
    if shown in {".", ""}:
        shown = "."
    out.append(style.bold("repo-radar") + "  " + style.cyan(shown))
    out.append("")

    out.append(_section(style, "REPO HEALTH", "green"))
    band = _band(style, result.score)
    out.append("  " + style.bold("%d/100" % round(result.score)) + "  grade "
               + style.bold(band(result.grade)) + "   " + band(bar(result.score, 28)))
    out.append("  " + style.dim(_verdict(result)))
    out.append("")

    for name in SCORE_WEIGHTS:
        value = result.scores.get(name, 0.0)
        out.append("  " + pad(name, 13) + _band(style, value)(bar(value, 18)) + " "
                   + style.bold("%5.1f" % value)
                   + style.dim("   weight %2d%%" % SCORE_WEIGHTS[name]))
    out.append("")

    if diff is not None:
        out.extend(_render_diff(diff, style))

    sev = result.severity
    out.append(_section(style, "FINDINGS", "red"))
    out.append("  " + "   ".join(_severity_count(style, level, sev[level])
                                 for level in ("high", "medium", "low", "info"))
               + style.dim("   (%d total)" % len(result.findings)))
    shown_findings = result.top_findings(top)
    for finding in shown_findings:
        out.append("  " + _format_finding(finding, style))
    if len(result.findings) > len(shown_findings):
        out.append(style.dim("  ... %d more findings (use --top N to widen)"
                             % (len(result.findings) - len(shown_findings))))
    out.append("")

    out.append(_section(style, "CODEBASE", "blue"))
    langs = sorted(result.languages.values(), key=lambda s: (-s.code, s.name))
    top_langs = [s for s in langs if s.code > 0][:6]
    for stat in top_langs:
        share = pct(stat.code, result.code_lines)
        band = getattr(style, LANG_TONE.get(stat.name, "blue"))
        out.append("  " + pad(stat.name, 14) + style.bold("%7s" % human_int(stat.code))
                   + style.dim(" code  %5.1f%%  " % share) + band(bar(share, 14)))
    other = len([s for s in langs if s.code > 0]) - len(top_langs)
    if other > 0:
        out.append(style.dim("  + %d more languages" % other))
    out.append("  " + style.dim("%s files · %s · %s code lines · %s comment lines" % (
        human_int(result.total_files), human_size(result.total_bytes),
        human_int(result.code_lines), human_int(result.comment_lines))))

    if eco:
        bits: list[str] = []
        if eco.entry_points:
            bits.append("entry: " + ", ".join(sorted({k for _, k in eco.entry_points})[:3]))
        if eco.test_frameworks:
            bits.append("tests: " + ", ".join(eco.test_frameworks))
        if eco.ci_systems:
            bits.append("ci: " + ", ".join(sorted(set(eco.ci_systems))))
        if eco.manifests:
            bits.append("deps: %d (%s pinned)"
                        % (eco.dependency_total, "%.0f%%" % eco.pin_ratio))
        if bits:
            out.append("  " + style.dim(" · ".join(bits)))
    out.append("")

    if show_git and result.git and result.git.available:
        out.append(_section(style, "HISTORY", "magenta"))
        git = result.git
        out.append("  " + style.dim("%s commits · %s authors · %s → %s (%s days) · branch %s"
                   % (human_int(git.commits), git.author_count,
                      git.first_commit_date or "?", git.last_commit_date or "?",
                      human_int(git.days_span), git.branch or "?")))
        if git.authors:
            out.append("  " + style.dim("top authors  ") + " · ".join(
                "%s (%d)" % (name, count) for name, count in git.authors[:3]))
        churn = [c for c in git.hotspots if c.commits > 0][:5]
        if churn:
            peak = max(c.score for c in churn) or 1.0
            out.append("  " + style.bold("churn hotspots") + style.dim("   commits x size"))
            for item in churn:
                out.append("  " + pad(truncate(item.rel, 34), 36)
                           + style.bold("%4d" % item.commits) + style.dim(" commits  ")
                           + style.cyan(bar(100.0 * item.score / peak, 10))
                           + style.dim("  %5d LOC  score %.1f" % (item.loc, item.score)))
        out.append("")

    graph = result.graph
    if graph is not None:
        out.append(_section(style, "GRAPH", "cyan"))
        nodes = len(set(graph.edges) | set(graph.reverse))
        edges = sum(len(v) for v in graph.edges.values())
        out.append("  " + style.dim("%d modules in graph · %d internal imports · %d dead-code smells · %d cycle(s)"
                   % (nodes, edges, len(result.dead_files), len(result.cycles))))
        for rel in result.dead_files[:3]:
            out.append("  " + style.yellow("never imported") + "  " + rel)
        if result.cycles:
            out.append("  " + style.yellow("import cycle") + "  "
                       + " → ".join(result.cycles[0][:4]))
        out.append("")

    out.append(style.dim("scan finished in %.0f ms · %d files read, %d skipped"
                         % (result.duration_ms, result.total_files, len(result.skipped))))
    return "\n".join(out)


def _severity_count(style: Style, level: str, count: int) -> str:
    text = "%s %d %s" % (SEVERITY_GLYPH[level], count, level)
    return _tone(style, level)(text) if count else style.dim(text)


def _format_finding(finding: Finding, style: Style) -> str:
    label = _tone(style, finding.severity)(
        "%s %-6s" % (SEVERITY_GLYPH.get(finding.severity, "·"), finding.severity.upper()))
    location = finding.path or "-"
    if finding.line:
        location += ":" + str(finding.line)
    return (label + " " + style.dim(finding.rule) + "  " + truncate(finding.title, 50) + "\n"
            + "      " + pad(truncate(location, 30), 31)
            + style.dim(truncate(finding.detail, 38)))


def _render_diff(diff: BaselineDiff, style: Style) -> list[str]:
    """The BASELINE section: score movement, sub-score movement, finding movement."""
    out: list[str] = [_section(style, "BASELINE", "magenta")]
    out.append("  " + style.dim("compared with  ") + style.cyan(diff.label))
    delta = diff.delta
    if delta > 0:
        change = style.green("▲ +%.1f" % delta)
    elif delta < 0:
        change = style.red("▼ %.1f" % delta)
    else:
        change = style.dim("= 0.0")
    out.append("  " + style.bold("%.1f" % diff.score_before) + style.dim(" → ")
               + style.bold("%.1f" % diff.score_after) + "   " + change
               + style.dim("   grade %s → %s" % (diff.grade_before, diff.grade_after)))

    moved = [(name, value) for name, value in diff.sub_deltas().items() if abs(value) >= 0.05]
    if moved:
        parts = []
        for name, value in moved:
            tone = style.green if value > 0 else style.red
            parts.append(style.dim(name + " ") + tone("%+.1f" % value))
        out.append("  " + style.dim("sub-scores   ") + style.dim(" · ").join(parts))
    else:
        out.append("  " + style.dim("sub-scores   unchanged"))
    out.append("  " + style.dim("findings     ") + style.red("+%d new" % len(diff.added))
               + style.dim(" · ") + style.green("%d resolved" % len(diff.resolved))
               + style.dim(" · %d unchanged" % diff.unchanged))
    for finding in diff.added[:6]:
        out.append("  " + style.red("NEW     ") + _diff_row(finding, style))
    for finding in diff.resolved[:6]:
        out.append("  " + style.green("RESOLVED") + _diff_row(finding, style))
    if len(diff.added) > 6:
        out.append(style.dim("  ... %d more new findings" % (len(diff.added) - 6)))
    if len(diff.resolved) > 6:
        out.append(style.dim("  ... %d more resolved findings" % (len(diff.resolved) - 6)))
    out.append("")
    return out


def _diff_row(finding: Finding, style: Style) -> str:
    location = finding.path or "-"
    if finding.line:
        location += ":" + str(finding.line)
    return (" " + _tone(style, finding.severity)("%-6s" % finding.severity.upper())
            + " " + style.dim(finding.rule) + "  " + truncate(finding.title, 36)
            + style.dim("  " + truncate(location, 30)))


def render_explain(exp: Explanation, colour: bool = True) -> str:
    """Render the explain command's report for one module."""
    style = Style(colour)
    out: list[str] = []
    out.append(style.bold("repo-radar") + "  " + style.cyan("explain") + "  "
               + style.cyan(exp.path))
    out.append("")
    out.append(_section(style, "MODULE", "green"))
    out.append("  " + exp.summary)
    if exp.parse_error:
        out.append("  " + style.red("parse error: " + exp.parse_error))
    out.append("  " + style.dim("%s · %s lines · %s code · %s comments · %s blank"
                                % (exp.language, human_int(exp.lines), human_int(exp.code),
                                   human_int(exp.comments), human_int(exp.blanks))))
    out.append("  " + style.dim("complexity %d · hardest %s (%d branch points) · docstring coverage %.0f%%"
                                % (exp.complexity, exp.hardest_function or "-",
                                   exp.max_function_branches, exp.docstring_coverage)))
    if exp.docstring:
        first = exp.docstring.strip().splitlines()[0]
        out.append("  " + style.dim("docstring: " + truncate(first, 58)))
    out.append("")

    out.append(_section(style, "PUBLIC API", "blue"))
    if not exp.symbols:
        out.append("  " + style.dim("no public symbols detected"))
    for symbol in exp.symbols:
        marker = style.green("●") if not symbol.name.startswith("_") else style.dim("○")
        kind = style.dim("%-9s" % symbol.kind)
        doc = " ".join(symbol.doc.split())[:60]
        out.append("  " + marker + " " + kind + pad(symbol.name, 22)
                   + style.dim(("L%d" % symbol.line).rjust(6)) + "  " + doc)
    if exp.imports:
        out.append("")
        out.append(_section(style, "IMPORTS", "cyan"))
        out.append("  " + style.dim(truncate(", ".join(exp.imports), 68)))
    return "\n".join(out)
