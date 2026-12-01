"""
Cocoa Island
============
Fifty animals pass a story around. Then an AI bot joins in.

    python -m cocoa_island --mock                 # offline dry run: no keys, no cost
    python -m cocoa_island                        # every world in config.yaml
    python -m cocoa_island --worlds W0 W1         # just these worlds
    python -m cocoa_island --rounds 5             # quick look
    python -m cocoa_island --analyze-only runs/<folder>   # re-run the analysis, keep the simulation

Results land in runs/<timestamp>/. Open report.html.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Missing pyyaml. Run: pip install -r requirements.txt")

from . import __version__
from .analysis import analyze_all
from .export import clean, export
from .llm import LLM, LLMError
from .report import build_report
from .world import World

ROOT = Path(__file__).resolve().parent.parent


def load_env(path):
    """Minimal .env reader, so there's one less dependency."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def dump_yaml(path, data):
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), "utf-8")


def sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=5).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def finish(out, results, story, cfg, prompts, llm, mock):
    """Analysis → analysis.json, data/*.csv, report.html."""
    print("\nAnalyzing…")
    analyze_all(results, story, cfg, prompts, llm)
    (out / "analysis.json").write_text(json.dumps([clean(r) for r in results], indent=1), "utf-8")
    export(results, out / "data", seed=cfg["simulation"]["random_seed"])
    (out / "report.html").write_text(build_report(results, story, cfg, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"), "mock": mock}), "utf-8")


def main():
    ap = argparse.ArgumentParser(prog="python -m cocoa_island",
                                 description="Cocoa Island: what happens to a story when an AI bot joins the feed.")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--story", default="story.yaml")
    ap.add_argument("--prompts", default="prompts.yaml")
    ap.add_argument("--worlds", nargs="*", help="run only these worlds, e.g. --worlds W0 W1")
    ap.add_argument("--rounds", type=int, help="override the number of rounds")
    ap.add_argument("--replicates", type=int, help="override the number of runs per world")
    ap.add_argument("--mock", action="store_true", help="offline dry run with random output")
    ap.add_argument("--runs-dir", default="runs", help="where results (and the model cache) go")
    ap.add_argument("--analyze-only", metavar="RUN_DIR",
                    help="re-analyze an existing run with the current analysis code, prompts and analyst models")
    args = ap.parse_args()

    here = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p
    load_env(ROOT / ".env")
    cfg, prompts = load_yaml(here(args.config)), load_yaml(here(args.prompts))
    runs = here(args.runs_dir)

    try:
        if args.analyze_only:
            out = Path(args.analyze_only)
            story = load_yaml(out / "story_used.yaml")          # must match the simulation
            mock = (json.loads((out / "run_info.json").read_text("utf-8")).get("mock")
                    if (out / "run_info.json").exists() else args.mock)
            results = [json.loads(f.read_text("utf-8")) for f in sorted((out / "sim").glob("*.json"))]
            if not results:
                sys.exit(f"No simulation files in {out / 'sim'}.")
            cfg["simulation"] = load_yaml(out / "config_used.yaml")["simulation"]
            llm = LLM(cfg["models"], mock=mock, cache_path=runs / "llm_cache.jsonl",
                      workers=cfg["simulation"].get("parallel", 4))
            print(f"Re-analyzing {len(results)} run(s) in {out}")
            finish(out, results, story, cfg, prompts, llm, mock)
            print(f"Done. {llm.new_calls} new model calls.\nReport: {out / 'report.html'}")
            return

        story = load_yaml(here(args.story))
        sim = cfg["simulation"]
        if args.rounds:
            sim["rounds"] = args.rounds
        if args.replicates:
            sim["replicates"] = args.replicates
        worlds = [w for w in cfg["worlds"] if not args.worlds or w["id"] in args.worlds]
        if not worlds:
            sys.exit("No matching worlds. Check --worlds.")
        out = runs / (datetime.now().strftime("%Y%m%d-%H%M%S") + ("-mock" if args.mock else ""))
        (out / "sim").mkdir(parents=True, exist_ok=True)
        llm = LLM(cfg["models"], mock=args.mock, cache_path=runs / "llm_cache.jsonl", workers=sim.get("parallel", 4))
        for name, data in (("config_used.yaml", cfg), ("story_used.yaml", story), ("prompts_used.yaml", prompts)):
            dump_yaml(out / name, data)
        print(f"Cocoa Island: {len(worlds)} world(s) × {sim['replicates']} run(s) × {sim['rounds']} rounds"
              + (" — dry run" if args.mock else ""))

        results = []
        for w in worlds:
            for rep in range(sim["replicates"]):
                print(f"\n{w['id']} · {w['name']} (run {rep + 1})")
                world = World(story, sim, w, prompts, llm, rep)
                world.run(sim["rounds"])
                res = world.result(sim["rounds"])
                (out / "sim" / f"{w['id']}_run{rep + 1}.json").write_text(json.dumps(res, indent=1), "utf-8")
                results.append(res)
        finish(out, results, story, cfg, prompts, llm, args.mock)
    except LLMError as e:
        sys.exit(f"\n{e}")

    (out / "run_info.json").write_text(json.dumps({
        "cocoa_island": __version__, "git_commit": git_commit(), "python": platform.python_version(),
        "finished": datetime.now().isoformat(timespec="seconds"), "mock": args.mock,
        "models": {role: m["model"] for role, m in cfg["models"].items()},
        "hashes": {"config": sha(cfg), "story": sha(story), "prompts": sha(prompts)},
        "model_calls": {"new": llm.new_calls, "from_cache": llm.cached_calls},
    }, indent=1), "utf-8")
    print(f"\nDone. {llm.new_calls} new model calls ({llm.cached_calls} from cache).\nReport: {out / 'report.html'}")


if __name__ == "__main__":
    main()
