"""Self-contained HTML dashboard: inline CSS, inline JS, inline SVG, no network.

The page opens from a local file with the network switched off: no CDN, no fonts
and no images are fetched. The small script only filters the findings table and
toggles the colour theme; every number on the page was measured by the scan.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

from .baseline import BaselineDiff
from .findings import RULES, rule_frequency, severity_counts
from .scan import ScanResult
from .scoring import SCORE_WEIGHTS, SUBSCORE_HINTS
from .utils import human_int, human_size, pct

SEVERITY_COLOURS = {
    "high": "#f87171",
    "medium": "#fbbf24",
    "low": "#38bdf8",
    "info": "#94a3b8",
}

LANGUAGE_COLOURS = {
    "Python": "#4ade80", "TypeScript": "#60a5fa", "JavaScript": "#facc15",
    "Go": "#22d3ee", "Rust": "#fb923c", "Java": "#f472b6", "C": "#a78bfa",
    "C++": "#c084fc", "Shell": "#fbbf24", "HTML": "#fb7185", "CSS": "#818cf8",
    "Markdown": "#e2e8f0", "JSON": "#38bdf8", "YAML": "#94a3b8",
    "TOML": "#60a5fa", "SQL": "#f472b6", "Docker": "#22d3ee",
}

TILE_COLOURS = ("#4ade80", "#38bdf8", "#a78bfa", "#fbbf24", "#f472b6", "#22d3ee")

CSS = """
* { box-sizing: border-box; }
:root {
  color-scheme: dark;
  --bg:#070b13; --panel:#0f1725; --panel2:#0b1320; --line:#1b2738; --line2:#141f2e;
  --text:#e3e9f2; --muted:#8ea0b9; --faint:#5d6d85; --track:#16202f;
  --shadow:0 22px 50px rgba(0,0,0,.45); --hi:rgba(255,255,255,.035);
  --green:#4ade80; --yellow:#fbbf24; --red:#f87171; --cyan:#38bdf8; --violet:#a78bfa;
  --link:#93c5fd;
}
:root[data-theme="light"] {
  color-scheme: light;
  --bg:#eef2f8; --panel:#ffffff; --panel2:#f6f8fc; --line:#dbe4ef; --line2:#e8eef6;
  --text:#101828; --muted:#4a5b74; --faint:#8190a6; --track:#e6ecf4;
  --shadow:0 14px 34px rgba(16,24,40,.08); --hi:rgba(16,24,40,.025);
  --link:#1d4ed8;
}
html { scroll-behavior: smooth; }
body { margin:0; background:var(--bg); color:var(--text);
  font:14px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  -webkit-font-smoothing:antialiased;
  background-image:radial-gradient(900px 480px at 88% -8%,rgba(74,222,128,.10),transparent 60%),
                   radial-gradient(760px 420px at -10% 4%,rgba(56,189,248,.10),transparent 58%); }
.mono { font-family:ui-monospace,"Cascadia Mono",Consolas,"SF Mono",Menlo,monospace; }
.topbar { display:flex; align-items:center; justify-content:space-between; gap:16px;
  padding:12px 28px; border-bottom:1px solid var(--line2); background:var(--bg);
  position:sticky; top:0; z-index:9; }
.brand { display:flex; align-items:center; gap:10px; font-weight:700; font-size:15px; letter-spacing:-.01em; }
.brand .mark { color:var(--green); display:inline-flex; align-items:center; }
.brand .ver { color:var(--faint); font-weight:600; font-size:11.5px; border:1px solid var(--line);
  padding:1px 8px; border-radius:999px; }
.actions { display:flex; align-items:center; gap:10px; }
.ghost { display:inline-flex; align-items:center; gap:6px; background:transparent; color:var(--muted);
  border:1px solid var(--line); border-radius:8px; padding:5px 11px; font:inherit; font-size:12.5px;
  cursor:pointer; text-decoration:none; transition:color .15s, border-color .15s, background .15s; }
.ghost:hover { color:var(--text); border-color:var(--faint); background:var(--hi); }
.wrap { max-width:1080px; margin:0 auto; padding:30px 28px 64px; }
h2 { font-size:12px; text-transform:uppercase; letter-spacing:.14em; color:var(--muted);
  margin:38px 0 12px; font-weight:700; }
.hero { display:grid; grid-template-columns:1fr auto; gap:28px; align-items:center;
  padding:26px 28px; border:1px solid var(--line); border-radius:18px;
  background:linear-gradient(135deg,var(--panel) 0%,var(--panel2) 100%); box-shadow:var(--shadow); }
.eyebrow { font-size:11px; text-transform:uppercase; letter-spacing:.16em; color:var(--faint); font-weight:700; }
h1 { font-size:30px; line-height:1.15; margin:6px 0 8px; letter-spacing:-.02em; }
.path { color:var(--muted); font-size:12.5px; word-break:break-all; }
.pills { display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; }
.chip-soft { background:var(--track); color:var(--muted); border-radius:999px; padding:3px 11px; font-size:12px; }
.verdict { margin:14px 0 0; font-size:14px; }
.hero-score { display:flex; flex-direction:column; align-items:center; gap:10px; min-width:186px; }
.score-wrap { position:relative; width:150px; height:150px; }
.ring { display:block; }
.ring-track { fill:none; stroke:var(--track); stroke-width:12; }
.ring-value { fill:none; stroke-width:12; stroke-linecap:round; transform:rotate(-90deg);
  transform-origin:75px 75px; }
.score-centre { position:absolute; inset:0; display:flex; flex-direction:column;
  align-items:center; justify-content:center; }
.score-num { font-size:42px; font-weight:800; line-height:1; letter-spacing:-.04em;
  font-variant-numeric:tabular-nums; }
.score-den { color:var(--faint); font-size:12px; margin-top:3px; }
.grade { display:inline-block; padding:3px 12px; border-radius:999px; font-size:11.5px;
  font-weight:800; letter-spacing:.08em; }
.tiles { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-top:16px; }
.tile { position:relative; background:var(--panel); border:1px solid var(--line);
  border-radius:14px; padding:14px 16px 13px; overflow:hidden;
  transition:border-color .15s, transform .15s; }
.tile::before { content:""; position:absolute; left:0; top:0; bottom:0; width:3px;
  background:var(--c, var(--line)); }
.tile:hover { border-color:var(--faint); transform:translateY(-1px); }
.tile-k { color:var(--faint); font-size:11px; text-transform:uppercase; letter-spacing:.1em;
  font-weight:700; }
.tile-v { font-size:23px; font-weight:700; margin-top:5px; letter-spacing:-.01em; }
.tile-m { color:var(--muted); font-size:12px; margin-top:2px; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }
.scores { display:grid; grid-template-columns:1fr 1fr; gap:12px 20px; }
.score { background:var(--panel); border:1px solid var(--line); border-radius:14px;
  padding:13px 16px 12px; }
.score-head { display:flex; align-items:baseline; gap:10px; }
.score-name { font-weight:700; font-size:13.5px; }
.score-val { margin-left:auto; font-size:18px; font-weight:800; font-variant-numeric:tabular-nums; }
.score-weight { color:var(--faint); font-size:11.5px; min-width:34px; text-align:right; }
.track { height:8px; border-radius:999px; background:var(--track); margin-top:9px; overflow:hidden; }
.fill { display:block; height:100%; border-radius:999px; }
.score-hint { color:var(--faint); font-size:11.5px; margin-top:7px; }
.langs { display:flex; gap:30px; align-items:center; background:var(--panel);
  border:1px solid var(--line); border-radius:14px; padding:18px 20px; }
.donut-wrap { position:relative; width:164px; height:164px; flex:0 0 auto; }
.donut-track { fill:none; stroke:var(--track); }
.donut-centre { position:absolute; inset:0; display:flex; flex-direction:column;
  align-items:center; justify-content:center; }
.donut-centre b { font-size:22px; font-weight:800; letter-spacing:-.02em; }
.donut-centre span { color:var(--faint); font-size:11px; }
.lang-list { flex:1; display:grid; gap:8px; min-width:0; }
.lang-row { display:grid; grid-template-columns:12px 108px 1fr 78px 60px; align-items:center;
  gap:10px; font-size:13px; }
.dot { width:10px; height:10px; border-radius:3px; display:inline-block; }
.lang-name { font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.lang-bar { height:6px; border-radius:999px; background:var(--track); overflow:hidden; }
.lang-bar i { display:block; height:100%; border-radius:999px; }
.num { text-align:right; font-variant-numeric:tabular-nums; }
.muted { color:var(--muted); }
.faint { color:var(--faint); }
.sevbar { display:flex; height:8px; border-radius:999px; overflow:hidden;
  background:var(--track); margin-bottom:14px; max-width:340px; }
.sevbar span { display:block; height:100%; }
.toolbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between;
  gap:12px; margin-bottom:12px; }
.chips { display:flex; flex-wrap:wrap; gap:8px; }
.chip { display:inline-flex; align-items:center; gap:7px; background:var(--panel);
  color:var(--muted); border:1px solid var(--line); border-radius:999px; padding:5px 12px;
  font:inherit; font-size:12.5px; font-weight:600; cursor:pointer;
  transition:color .15s, border-color .15s, background .15s; }
.chip i { width:8px; height:8px; border-radius:50%; display:inline-block; }
.chip b { color:var(--faint); font-weight:700; }
.chip:hover { color:var(--text); border-color:var(--faint); }
.chip.active { color:var(--text); border-color:var(--green); background:var(--hi); }
.search input { width:240px; background:var(--panel); border:1px solid var(--line);
  border-radius:9px; color:var(--text); padding:7px 12px; font:inherit; font-size:13px;
  outline:none; }
.search input:focus { border-color:var(--cyan); }
.search input::placeholder { color:var(--faint); }
table { width:100%; border-collapse:collapse; font-size:13.5px; }
th { text-align:left; color:var(--faint); font-weight:700; font-size:10.5px;
  text-transform:uppercase; letter-spacing:.1em; padding:8px 10px 8px 0;
  border-bottom:1px solid var(--line); }
td { padding:9px 10px 9px 0; border-bottom:1px solid var(--line2); vertical-align:top; }
tbody tr:hover { background:var(--hi); }
.badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:10.5px;
  font-weight:800; letter-spacing:.06em; }
.rule { color:var(--faint); font-family:ui-monospace,Consolas,monospace; font-size:12px;
  white-space:nowrap; }
.path { color:var(--link); font-family:ui-monospace,Consolas,monospace; font-size:12px; }
.f-title { font-weight:600; }
.f-detail { color:var(--muted); font-size:12px; }
.empty { padding:18px; text-align:center; color:var(--faint); border:1px dashed var(--line);
  border-radius:12px; }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:14px;
  padding:16px 18px; }
.churn { display:grid; gap:9px; }
.churn-row { display:grid; grid-template-columns:230px 1fr 230px; gap:14px;
  align-items:center; font-size:13px; }
.churn-name { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.churn-track { height:8px; border-radius:999px; background:var(--track); overflow:hidden; }
.churn-fill { display:block; height:100%; border-radius:999px;
  background:linear-gradient(90deg,#38bdf8,#4ade80); }
.churn-meta { color:var(--muted); font-size:12px; text-align:right; white-space:nowrap; }
.diff { background:var(--panel); border:1px solid var(--line); border-radius:16px;
  padding:16px 20px; margin-top:16px; }
.diff-head { display:flex; flex-wrap:wrap; align-items:center; gap:14px; }
.diff-score { font-size:22px; font-weight:800; letter-spacing:-.01em;
  font-variant-numeric:tabular-nums; }
.diff-delta { padding:3px 10px; border-radius:999px; font-weight:800; font-size:12.5px; }
.diff-delta.up { color:#34d399; background:rgba(52,211,153,.15); }
.diff-delta.down { color:#f87171; background:rgba(248,113,113,.15); }
.diff-delta.flat { color:var(--muted); background:var(--track); }
.diff-sub { color:var(--faint); font-size:12px; margin-left:auto; }
.diff-moves { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }
.move { display:inline-flex; gap:7px; align-items:center; background:var(--track);
  border-radius:8px; padding:3px 10px; font-size:12px; }
.move b { font-variant-numeric:tabular-nums; }
.move.up b { color:#34d399; }
.move.down b { color:#f87171; }
.diff-list { margin-top:12px; display:grid; gap:6px; }
.diff-item { display:flex; flex-wrap:wrap; align-items:center; gap:10px; font-size:12.5px; }
footer { margin-top:44px; padding-top:18px; border-top:1px solid var(--line2);
  color:var(--faint); font-size:12px; display:flex; justify-content:space-between;
  gap:16px; flex-wrap:wrap; }
footer a { color:var(--muted); text-decoration:none; }
footer a:hover { color:var(--text); }
@media (max-width: 840px) {
  .wrap { padding:20px 16px 48px; }
  .hero { grid-template-columns:1fr; }
  .tiles { grid-template-columns:1fr 1fr; }
  .scores { grid-template-columns:1fr; }
  .langs { flex-direction:column; align-items:stretch; }
  .churn-row { grid-template-columns:1fr; }
  .search input { width:100%; }
}
@media print {
  .topbar { position:static; }
  .toolbar { display:none; }
}
"""

SCRIPT = """
(function () {
  var root = document.documentElement;
  var toggle = document.getElementById('theme-toggle');
  function applyTheme(name) {
    if (name === 'light') { root.setAttribute('data-theme', 'light'); }
    else { root.removeAttribute('data-theme'); }
  }
  try {
    if (localStorage.getItem('repo-radar-theme') === 'light') { applyTheme('light'); }
  } catch (err) { /* file:// pages may have storage disabled */ }
  if (toggle) {
    toggle.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      applyTheme(next);
      try { localStorage.setItem('repo-radar-theme', next); } catch (err) { /* ignore */ }
    });
  }
  var rows = Array.prototype.slice.call(document.querySelectorAll('tr.finding'));
  var buttons = Array.prototype.slice.call(document.querySelectorAll('.chip[data-filter]'));
  var search = document.getElementById('finding-search');
  var count = document.getElementById('findings-count');
  var empty = document.getElementById('findings-empty');
  var filters = { severity: 'all', query: '' };
  function render() {
    var visible = 0;
    rows.forEach(function (row) {
      var sev = row.getAttribute('data-sev');
      var text = row.getAttribute('data-search') || '';
      var show = (filters.severity === 'all' || sev === filters.severity)
        && (!filters.query || text.indexOf(filters.query) !== -1);
      row.hidden = !show;
      if (show) { visible += 1; }
    });
    buttons.forEach(function (button) {
      button.classList.toggle('active', button.getAttribute('data-filter') === filters.severity);
    });
    if (count) { count.textContent = 'Showing ' + visible + ' of ' + rows.length + ' findings'; }
    if (empty) { empty.hidden = !(rows.length > 0 && visible === 0); }
  }
  buttons.forEach(function (button) {
    button.addEventListener('click', function () {
      filters.severity = button.getAttribute('data-filter');
      render();
    });
  });
  if (search) {
    search.addEventListener('input', function () {
      filters.query = search.value.trim().toLowerCase();
      render();
    });
  }
  document.addEventListener('keydown', function (event) {
    if (event.key === '/' && search && document.activeElement !== search) {
      event.preventDefault();
      search.focus();
    }
  });
  render();
})();
"""


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _version() -> str:
    from . import __version__

    return __version__


def _svg_donut(items: list[tuple[str, float]], size: int = 164,
               stroke: int = 18) -> str:
    """Language mix as a donut. Items are (label, value) with value in percent."""
    radius = (size - stroke) / 2.0
    circumference = 2 * 3.141592653589793 * radius
    parts = []
    offset = 0.0
    for label, value in items:
        fraction = max(0.0, min(100.0, value)) / 100.0
        dash = fraction * circumference
        colour = LANGUAGE_COLOURS.get(label, "#64748b")
        parts.append(
            '<circle r="%.2f" cx="%.2f" cy="%.2f" fill="none" stroke="%s" stroke-width="%d" '
            'stroke-dasharray="%.2f %.2f" stroke-dashoffset="%.2f" '
            'transform="rotate(-90 %.2f %.2f)"/>'
            % (radius, size / 2, size / 2, colour, stroke, dash,
               circumference - dash, -offset, size / 2, size / 2))
        offset += dash
    return ('<svg width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="language mix">'
            '<circle class="donut-track" r="%.2f" cx="%.2f" cy="%.2f" stroke-width="%d"/>'
            "%s</svg>" % (size, size, size, size, radius, size / 2, size / 2, stroke,
                          "".join(parts)))


def _score_ring(score: float, colour: str) -> str:
    """The hero gauge: a circular track with an arc for the score."""
    radius = 60.0
    circumference = 2 * 3.141592653589793 * radius
    offset = circumference * (1.0 - max(0.0, min(100.0, score)) / 100.0)
    return (
        '<svg class="ring" width="150" height="150" viewBox="0 0 150 150" role="img" '
        'aria-label="health score %d out of 100">'
        '<circle class="ring-track" cx="75" cy="75" r="60"/>'
        '<circle class="ring-value" cx="75" cy="75" r="60" '
        'style="stroke:%s;stroke-dasharray:%.2f;stroke-dashoffset:%.2f"/>'
        "</svg>" % (round(score), colour, circumference, offset)
    )


def _grade_colour(score: float) -> str:
    if score >= 80:
        return "#4ade80"
    if score >= 60:
        return "#fbbf24"
    return "#f87171"


def _badge(severity: str, text: str | None = None) -> str:
    colour = SEVERITY_COLOURS.get(severity, "#94a3b8")
    return ('<span class="badge" style="background:%s1f;color:%s;border:1px solid %s44">%s</span>'
            % (colour, colour, colour, _esc((text or severity).upper())))


def build_html(result: ScanResult, top: int = 10, title: str | None = None,
               diff: BaselineDiff | None = None) -> str:
    """Render the whole dashboard as one self-contained HTML document."""
    eco = result.ecosystem
    sev = severity_counts(result.findings)
    langs = sorted((s for s in result.languages.values() if s.code > 0),
                   key=lambda s: (-s.code, s.name))
    heading = title or "repo-radar"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    colour = _grade_colour(result.score)
    out: list[str] = []
    out.append('<!doctype html><html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    out.append('<meta name="generator" content="repo-radar %s">' % _esc(_version()))
    out.append("<title>%s · %s</title><style>%s</style></head><body>"
               % (_esc(heading), _esc(result.root.name), CSS))

    out.append('<header class="topbar"><div class="brand">'
               '<svg class="mark" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">'
               '<circle cx="9" cy="9" r="7.2" fill="none" stroke="currentColor" stroke-width="1.6" '
               'opacity=".45"/><circle cx="9" cy="9" r="3.4" fill="none" stroke="currentColor" '
               'stroke-width="1.6" opacity=".8"/><circle cx="9" cy="9" r="1.4" '
               'fill="currentColor"/></svg>'
               "<span>repo-radar</span><span class=\"ver\">v%s</span></div>"
               '<div class="actions"><a class="ghost" href="https://github.com/kele-tao/repo-radar">'
               "GitHub</a>"
               '<button class="ghost" id="theme-toggle" type="button" '
               'aria-label="Toggle colour theme">'
               '<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">'
               '<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.5"/>'
               '<path d="M8 1.8a6.2 6.2 0 0 1 0 12.4z" fill="currentColor"/></svg>Theme</button>'
               "</div></header>"
               % _esc(_version()))

    out.append('<main class="wrap">')

    # --- hero -------------------------------------------------------------
    out.append('<section class="hero"><div class="hero-copy">')
    out.append('<div class="eyebrow">repository health report</div>')
    out.append("<h1>%s</h1>" % _esc(heading))
    out.append('<div class="path mono">%s</div>' % _esc(result.root))
    out.append('<div class="pills">')
    out.append('<span class="chip-soft">%s files</span>' % human_int(result.total_files))
    out.append('<span class="chip-soft">%s</span>' % human_size(result.total_bytes))
    out.append('<span class="chip-soft">%s code lines</span>' % human_int(result.code_lines))
    out.append('<span class="chip-soft">scanned in %.0f ms</span>' % result.duration_ms)
    out.append("</div>")
    out.append('<p class="verdict">%s</p>' % _esc(_verdict(result)))
    out.append('</div><div class="hero-score">')
    out.append('<div class="score-wrap">%s<div class="score-centre">'
               '<span class="score-num" style="color:%s">%d</span>'
               '<span class="score-den">/100</span></div></div>'
               % (_score_ring(result.score, colour), colour, round(result.score)))
    out.append('<div class="grade" style="background:%s1f;color:%s;border:1px solid %s55">GRADE %s</div>'
               % (colour, colour, colour, _esc(result.grade)))
    out.append("</div></section>")

    # --- baseline diff ----------------------------------------------------
    if diff is not None:
        out.extend(_diff_panel(diff))

    # --- tiles ------------------------------------------------------------
    commits = result.git.commits if result.git and result.git.available else 0
    authors = result.git.author_count if result.git and result.git.available else 0
    days = result.git.days_span if result.git else 0
    tiles = [
        ("code lines", human_int(result.code_lines),
         "%s comment" % ("%.0f%%" % pct(result.comment_lines, result.code_lines))),
        ("files", human_int(result.total_files), human_size(result.total_bytes)),
        ("languages", str(len(langs)), " · ".join(s.name for s in langs[:3]) or "none"),
        ("entry points", str(len(eco.entry_points) if eco else 0),
         (", ".join(eco.test_frameworks) if eco else "none detected") or "none"),
        ("dependencies", str(eco.dependency_total if eco else 0),
         "%.0f%% pinned" % (eco.pin_ratio if eco else 0.0)),
        ("git history", human_int(commits), "%d authors · %d days" % (authors, days)),
    ]
    out.append('<div class="tiles">')
    for index, (key, value, meta) in enumerate(tiles):
        out.append(_card(key, value, meta, TILE_COLOURS[index % len(TILE_COLOURS)]))
    out.append("</div>")

    # --- sub-scores -------------------------------------------------------
    out.append("<h2>Sub-scores</h2><div class=\"scores\">")
    for name in SCORE_WEIGHTS:
        value = result.scores.get(name, 0.0)
        out.append(_score_card(name, value, SCORE_WEIGHTS[name]))
    out.append("</div>")

    # --- languages --------------------------------------------------------
    out.append("<h2>Language mix</h2><div class=\"langs\">")
    top_langs = langs[:6]
    mix = [(s.name, pct(s.code, result.code_lines)) for s in top_langs]
    out.append('<div class="donut-wrap">%s<div class="donut-centre"><b>%s</b>'
               "<span>code lines</span></div></div>"
               % (_svg_donut(mix), human_int(result.code_lines)))
    out.append('<div class="lang-list">')
    peak = max([m[1] for m in mix], default=0.0) or 1.0
    for stat in top_langs:
        share = pct(stat.code, result.code_lines)
        lang_colour = LANGUAGE_COLOURS.get(stat.name, "#64748b")
        out.append(
            '<div class="lang-row"><span class="dot" style="background:%s"></span>'
            '<span class="lang-name">%s</span>'
            '<span class="lang-bar"><i style="width:%.1f%%;background:%s"></i></span>'
            '<span class="num mono">%s</span>'
            '<span class="num faint">%.1f%%</span></div>'
            % (lang_colour, _esc(stat.name), 100.0 * share / peak, lang_colour,
               human_int(stat.code), share))
    out.append("</div></div>")

    # --- findings (interactive) ------------------------------------------
    total_findings = len(result.findings)
    out.append('<h2 id="findings">Top findings</h2>')
    if total_findings:
        out.append('<div class="sevbar" aria-hidden="true">')
        for level in ("high", "medium", "low", "info"):
            if sev[level]:
                out.append('<span style="width:%.1f%%;background:%s"></span>'
                           % (100.0 * sev[level] / total_findings, SEVERITY_COLOURS[level]))
        out.append("</div>")
    out.append('<div class="toolbar"><div class="chips" role="group" '
               'aria-label="Filter findings by severity">')
    out.append('<button class="chip active" type="button" data-filter="all">All '
               "<b>%d</b></button>" % total_findings)
    for level in ("high", "medium", "low", "info"):
        out.append('<button class="chip" type="button" data-filter="%s">'
                   '<i style="background:%s"></i>%s <b>%d</b></button>'
                   % (level, SEVERITY_COLOURS[level], level.capitalize(), sev[level]))
    out.append('</div><label class="search"><input id="finding-search" type="search" '
               'placeholder="Search findings  ( / )" aria-label="Search findings" '
               "autocomplete=\"off\"></label></div>")

    if not total_findings:
        out.append('<div class="empty">No findings: this scan came back clean.</div>')
    else:
        out.append('<table id="findings-table"><thead><tr><th>severity</th><th>rule</th>'
                   "<th>finding</th><th>location</th></tr></thead><tbody>")
        for finding in result.findings[:top]:
            out.append(_finding_row(finding))
        out.append("</tbody></table>")
        out.append('<div class="empty" id="findings-empty" hidden>'
                   "No findings match this filter.</div>")
        out.append('<div class="sub faint" id="findings-count">Showing %d of %d findings</div>'
                   % (min(top, total_findings), total_findings))
        if total_findings > top:
            out.append('<div class="sub faint">%d more findings across %d rules are not '
                       "embedded; run <code>repo-radar report . --out report.html --top %d</code> "
                       "to include them.</div>"
                       % (total_findings - top, len(rule_frequency(result.findings)),
                          total_findings))

    # --- frequent rules ---------------------------------------------------
    frequent = rule_frequency(result.findings)[:8]
    if frequent:
        out.append("<h2>Most frequent rules</h2><table><thead><tr><th>rule</th>"
                   "<th>count</th><th>finding</th><th>how to fix</th></tr></thead><tbody>")
        for rule_id, count, rule_title in frequent:
            rule = RULES.get(rule_id)
            out.append('<tr><td class="rule">%s</td><td>%s</td><td>%s</td>'
                       '<td class="f-detail">%s</td></tr>'
                       % (_esc(rule_id), _badge(rule.severity if rule else "info", str(count)),
                          _esc(rule_title), _esc(rule.fix if rule else "")))
        out.append("</tbody></table>")

    # --- churn ------------------------------------------------------------
    if result.git and result.git.available and result.git.hotspots:
        git = result.git
        out.append("<h2>Churn hotspots</h2>")
        out.append('<div class="faint" style="font-size:12px;margin:-4px 0 12px">'
                   "commit count x file size · %d commits · %s to %s</div>"
                   % (git.commits, _esc(git.first_commit_date or "?"),
                      _esc(git.last_commit_date or "?")))
        peak_churn = max((c.score for c in git.hotspots), default=0.0) or 1.0
        out.append('<div class="panel churn">')
        for item in git.hotspots[:8]:
            out.append(
                '<div class="churn-row"><span class="churn-name mono">%s</span>'
                '<span class="churn-track"><i class="churn-fill" style="width:%.1f%%"></i></span>'
                '<span class="churn-meta">%d commits · %s LOC · score %.1f</span></div>'
                % (_esc(item.rel), 100.0 * item.score / peak_churn, item.commits,
                   human_int(item.loc), item.score))
        out.append("</div>")

    # --- dependency graph -------------------------------------------------
    if result.dead_files or result.cycles:
        out.append("<h2>Dependency graph</h2><div class=\"panel\">")
        graph = result.graph
        if graph is not None:
            out.append('<div class="muted" style="font-size:12.5px">%d modules parsed · '
                       "%d internal imports · %d parse failures</div>"
                       % (graph.parsed, sum(len(v) for v in graph.edges.values()),
                          graph.failed))
        if result.dead_files:
            out.append('<div class="f-title" style="margin-top:10px">Never imported '
                       "(%d)</div><div class=\"diff-list\">" % len(result.dead_files))
            for rel in result.dead_files[:8]:
                out.append('<span class="path">%s</span>' % _esc(rel))
            out.append("</div>")
        for cycle in result.cycles[:2]:
            out.append('<div class="path" style="margin-top:8px">cycle: %s</div>'
                       % _esc(" → ".join(cycle)))
        out.append("</div>")

    out.append("<footer><span>Generated by repo-radar v%s · %s · every number above "
               "was measured by this scan.</span>"
               '<a href="https://github.com/kele-tao/repo-radar">github.com/kele-tao/repo-radar'
               "</a></footer></main><script>%s</script></body></html>"
               % (_esc(_version()), _esc(stamp), SCRIPT))
    return "\n".join(out)


def _card(key: str, value: str, meta: str, colour: str = "#4ade80") -> str:
    return ('<div class="tile" style="--c:%s"><div class="tile-k">%s</div><div class="tile-v">%s</div>'
            '<div class="tile-m">%s</div></div>'
            % (colour, _esc(key), _esc(value), _esc(meta)))


def _score_card(name: str, value: float, weight: float) -> str:
    colour = _grade_colour(value)
    return (
        '<div class="score"><div class="score-head"><span class="score-name">%s</span>'
        '<span class="score-val">%.1f</span><span class="score-weight">%d%%</span></div>'
        '<div class="track"><i class="fill" style="width:%.1f%%;background:%s"></i></div>'
        '<div class="score-hint">%s</div></div>'
        % (_esc(name), value, int(weight), max(0.0, min(100.0, value)), colour,
           _esc(SUBSCORE_HINTS.get(name, ""))))


def _finding_row(finding) -> str:
    location = (finding.path or "-") + (":" + str(finding.line) if finding.line else "")
    haystack = " ".join([finding.rule, finding.severity, finding.title, finding.detail,
                         finding.path or ""]).lower()
    return (
        '<tr class="finding" data-sev="%s" data-search="%s">'
        "<td>%s</td><td class=\"rule\">%s</td>"
        '<td><div class="f-title">%s</div><div class="f-detail">%s</div></td>'
        '<td class="path">%s</td></tr>'
        % (_esc(finding.severity), _esc(haystack), _badge(finding.severity),
           _esc(finding.rule), _esc(finding.title), _esc(finding.detail),
           _esc(location)))


def _diff_panel(diff: BaselineDiff) -> list[str]:
    """The baseline comparison panel: score movement, sub-score movement, finding movement."""
    delta = diff.delta
    if delta > 0:
        badge = '<span class="diff-delta up">▲ +%.1f</span>' % delta
    elif delta < 0:
        badge = '<span class="diff-delta down">▼ %.1f</span>' % delta
    else:
        badge = '<span class="diff-delta flat">= 0.0</span>'
    out: list[str] = ['<section class="diff" id="baseline" aria-label="Baseline comparison">']
    out.append('<div class="diff-head"><span class="eyebrow">versus baseline</span>'
               '<span class="diff-score">%.1f <span class="faint">→</span> %.1f</span> %s'
               '<span class="diff-sub">%s · grade %s → %s · %d new · %d resolved · %d unchanged'
               "</span></div>"
               % (diff.score_before, diff.score_after, badge, _esc(diff.label),
                  _esc(diff.grade_before), _esc(diff.grade_after), len(diff.added),
                  len(diff.resolved), diff.unchanged))
    moves = [(name, value) for name, value in diff.sub_deltas().items() if abs(value) >= 0.05]
    if moves:
        out.append('<div class="diff-moves">')
        for name, value in moves:
            tone = "up" if value > 0 else "down"
            out.append('<span class="move %s"><span>%s</span><b>%+.1f</b></span>'
                       % (tone, _esc(name), value))
        out.append("</div>")
    if diff.added or diff.resolved:
        out.append('<div class="diff-list">')
        for finding in diff.added[:10]:
            out.append(_diff_item("new", finding))
        for finding in diff.resolved[:10]:
            out.append(_diff_item("resolved", finding))
        out.append("</div>")
    out.append("</section>")
    return out


def _diff_item(kind: str, finding) -> str:
    location = (finding.path or "-") + (":" + str(finding.line) if finding.line else "")
    tag_colour = "#f87171" if kind == "new" else "#4ade80"
    return ('<div class="diff-item"><span class="badge" style="background:%s1f;color:%s;'
            'border:1px solid %s44">%s</span>%s<span class="rule">%s</span>'
            '<span class="f-title">%s</span><span class="path">%s</span></div>'
            % (tag_colour, tag_colour, tag_colour, kind.upper(), _badge(finding.severity),
               _esc(finding.rule), _esc(finding.title), _esc(location)))


def _verdict(result: ScanResult) -> str:
    sev = severity_counts(result.findings)
    if result.score >= 90:
        return "Production-ready: no high-severity findings."
    if result.score >= 80:
        return "Healthy with %d high-severity findings to tidy." % sev["high"]
    if result.score >= 70:
        return "Usable but under-documented: %d high-severity findings." % sev["high"]
    if result.score >= 60:
        return "Fragile: %d high-severity findings." % sev["high"]
    return "Risky: fix the high-severity findings before adding features."


def write_html(result: ScanResult, path, top: int = 10,
               title: str | None = None, diff: BaselineDiff | None = None) -> int:
    """Write the dashboard and return its size in bytes."""
    from .utils import write_text
    payload = build_html(result, top=top, title=title, diff=diff)
    write_text(path, payload)
    return len(payload.encode("utf-8"))
