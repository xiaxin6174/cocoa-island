"""End-to-end dry run: simulate, analyze, export, re-analyze. No network, a few seconds."""

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, "-m", "cocoa_island", *args], cwd=ROOT, capture_output=True, text=True, check=True)


def test_mock_run_and_reanalysis(tmp_path):
    run("--mock", "--rounds", "4", "--replicates", "2", "--worlds", "W0", "W1", "W4", "--runs-dir", str(tmp_path))
    out = next(tmp_path.glob("*-mock"))
    for name in ("report.html", "analysis.json", "run_info.json", "config_used.yaml", "story_used.yaml", "prompts_used.yaml"):
        assert (out / name).exists(), name
    for name in ("posts", "bot_posts", "claims", "summary", "spotcheck"):
        with open(out / "data" / f"{name}.csv", encoding="utf-8") as f:
            assert next(csv.reader(f)), name

    results = json.loads((out / "analysis.json").read_text("utf-8"))
    assert len(results) == 6
    by_world = {(r["world"]["id"], r["replicate"]): r for r in results}
    # same seed, same island: the population doesn't depend on the world
    assert by_world[("W0", 0)]["islanders"] == by_world[("W1", 0)]["islanders"]
    # the control world's answerer is not labeled as an AI; the bot is
    assert all(not p["shown_as_ai"] for p in by_world[("W4", 0)]["posts"] if p["is_bot"])
    assert all(p["shown_as_ai"] for p in by_world[("W1", 0)]["posts"] if p["is_bot"])
    # nobody to tag in W0
    assert not any(p["kind"] == "ask" for p in by_world[("W0", 0)]["posts"])
    for r in results:
        assert "summary" in r and "_texts" not in r

    # re-analysis uses the cache: no new model calls, same numbers
    before = (out / "analysis.json").read_text("utf-8")
    log = run("--analyze-only", str(out), "--runs-dir", str(tmp_path)).stdout
    assert "0 new model calls" in log
    assert json.loads(before) == json.loads((out / "analysis.json").read_text("utf-8"))
