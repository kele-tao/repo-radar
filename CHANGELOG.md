# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-23

### Added
- Baseline snapshots: `scan --save-baseline FILE` writes the score, sub-scores and
  every finding; `scan --baseline FILE` reports score movement, sub-score movement
  and new/resolved findings; `--max-drop N` fails with exit code 1 on a regression.
- `report --baseline FILE` embeds the same comparison as a panel in the dashboard.
- `scan --json` now carries a `baseline` object (`null` when no baseline was given).
- `--json` and `report` ignore a baseline file stored inside the scanned tree.
- Interactive dashboard: severity filter chips, findings search (`/`), a `show N of
  M` counter and a dark/light theme toggle that remembers the choice.

### Changed
- Terminal report redesigned: `▸` section markers with rules, grade-coloured
  score bars, severity bullets, per-language bar colours, churn bars, and a
  `BASELINE` section when a baseline is supplied.
- HTML dashboard redesigned: score ring gauge, stat tiles, sub-score cards,
  language donut with share bars, churn bars, rule fix column and a baseline panel.
- `scripts/make_artifacts.py` runs the CLI through the current interpreter with
  `src/` on `PYTHONPATH`, regenerates `docs/baseline.png` and `docs/demo_scan.json`,
  and no longer needs an editable install.

### Fixed
- README badge test count now matches the real suite (208 tests).

## [1.0.0] - 2026-11-23

### Added
- `scan` with a 0-100 health score, six weighted sub-scores and `--fail-under`.
- 20 risk rules (RR001-RR020) with stable ids, severity and a suggested fix.
- Git-aware history: commits, authors, span, churn hotspots (commits x size).
- Python/JS/TS/Go/Rust import graph, import cycles and never-imported modules.
- `explain` for per-module public API, docstring coverage and complexity.
- `report` writing one self-contained HTML dashboard with inline SVG bars.
- Language detection for 30+ languages plus docs, data and config categories.
- `.radar.yml` / `.radarignore` configuration and `REPO_RADAR_*` env overrides.
- Deterministic JSON output for every command.

[1.0.0]: https://github.com/kele-tao/repo-radar/releases/tag/v1.0.0
[1.1.0]: https://github.com/kele-tao/repo-radar/releases/tag/v1.1.0
