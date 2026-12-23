"""Regenerate every committed artifact from the current source.

Runs the real CLI (never hand-written output) and the provided screenshot
helpers, then prints the size of each file so a reviewer can verify.

    python scripts/make_artifacts.py

The CLI runs through the current interpreter with ``src/`` on PYTHONPATH, so the
script works straight from a clone without an editable install. The baseline
screenshot uses a throwaway copy of the demo repo in the system temp directory:
nothing outside ``docs/`` and ``benchmarks/`` is written.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT.parent / ".tools"
PY = sys.executable
DEMO = ROOT / "examples" / "demo-repo"
BASELINE_NAME = ".radar-baseline.json"

# The two lines planted in the baseline scenario: one new credential, one eval.
PROBE_MODULE = (
    'API_KEY = "demo-value-not-a-real-secret"\n\n\n'
    "def login(user_input):\n"
    "    eval(user_input)\n"
)


def cli_env() -> dict:
    """Environment for child processes: the package is importable without install."""
    env = dict(os.environ)
    source = str(ROOT / "src")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = source + (os.pathsep + existing if existing else "")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def cli_command(arguments: list[str]) -> str:
    """A shell command string that runs the CLI with the current interpreter."""
    return subprocess.list2cmdline([PY, "-m", "repo_radar", *arguments])


def run_step(target: str, command: list[str], cwd: Path, env: dict) -> int:
    print("+", " ".join(command[1:]))
    proc = subprocess.run(command, cwd=str(cwd), text=True, capture_output=True,
                          encoding="utf-8", errors="replace", env=env)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout + proc.stderr)
        return proc.returncode
    path = ROOT / target
    size = path.stat().st_size if path.exists() else 0
    print("  -> %s (%d bytes)" % (target, size))
    return 0


def build_baseline_scenario(env: dict) -> tuple[Path, str]:
    """Snapshot a copy of the demo repo, then plant two problems and delete one module.

    Returns the scenario directory (in the temp dir) and the command that shows
    the resulting baseline diff. The temp copy is what the screenshot renders.
    """
    work = Path(tempfile.mkdtemp(prefix="radar-baseline-"))
    repo = work / "demo-repo"
    shutil.copytree(DEMO, repo, ignore=shutil.ignore_patterns(".git"))
    subprocess.run([PY, "-m", "repo_radar", "scan", ".", "--no-git", "--quiet",
                    "--save-baseline", BASELINE_NAME],
                   cwd=str(repo), env=env, capture_output=True, check=True)
    (repo / "src" / "pulse" / "auth.py").write_text(PROBE_MODULE, encoding="utf-8")
    (repo / "src" / "pulse" / "report.py").unlink()
    command = cli_command(["scan", ".", "--no-git", "--baseline", BASELINE_NAME,
                           "--top", "3", "--colour"])
    return repo, command


def main() -> int:
    env = cli_env()
    steps: list[tuple[str, list[str], Path]] = [
        ("docs/dashboard.html",
         [PY, "-m", "repo_radar", "report", "examples/demo-repo", "--out",
          "docs/dashboard.html", "--top", "10", "--title", "repo-radar", "--no-colour"],
         ROOT),
        ("docs/dashboard.png",
         [PY, str(TOOLS / "screenshot.py"), "--html", "docs/dashboard.html", "--out",
          "docs/dashboard.png", "--full-page"],
         ROOT),
        ("docs/screenshot.png",
         [PY, str(TOOLS / "term_screenshot.py"), "--cmd",
          cli_command(["scan", "examples/demo-repo", "--top", "8", "--colour"]),
          "--out", "docs/screenshot.png", "--title", "repo-radar scan",
          "--cwd", str(ROOT), "--max-lines", "80"],
         ROOT),
    ]

    scenario, baseline_command = build_baseline_scenario(env)
    try:
        steps.append((
            "docs/baseline.png",
            [PY, str(TOOLS / "term_screenshot.py"), "--cmd", baseline_command,
             "--out", "docs/baseline.png", "--title", "repo-radar scan --baseline",
             "--cwd", str(scenario), "--max-lines", "80"],
            ROOT))
        steps.append(("benchmarks/results.json", [PY, "benchmarks/run.py"], ROOT))
        for target, command, cwd in steps:
            code = run_step(target, command, cwd, env)
            if code != 0:
                return code
    finally:
        shutil.rmtree(scenario.parent, ignore_errors=True)

    scan = subprocess.run([PY, "-m", "repo_radar", "scan", "examples/demo-repo", "--json"],
                          cwd=str(ROOT), env=env, capture_output=True)
    if scan.returncode != 0:
        sys.stderr.write(scan.stderr.decode("utf-8", "replace"))
        return scan.returncode
    json_path = ROOT / "docs" / "demo_scan.json"
    json_path.write_bytes(scan.stdout)
    print("  -> docs/demo_scan.json (%d bytes)" % json_path.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
