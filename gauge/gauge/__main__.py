"""CLI: python -m gauge [--sweep] [--gate thresholds.json] [--report DIR]"""
import argparse
import json
import sys
from pathlib import Path

from . import dataset, gate, report, runner
from .systems import PRESETS, CompassSystem

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="gauge", description="Evaluate the Compass assistant against a golden set.")
    p.add_argument("--dataset", type=Path, default=ROOT / "datasets" / "compass_golden.jsonl")
    p.add_argument("--configs", default=",".join(PRESETS), help="comma-separated presets to compare")
    p.add_argument("--primary", default="hybrid+fuzzy", help="config the gate and report headline use")
    p.add_argument("--sweep", action="store_true", help="tune thresholds on the dev split and add a 'tuned' run")
    p.add_argument("--gate", type=Path, help="thresholds JSON; exit 1 if the primary run falls below it")
    p.add_argument("--report", type=Path, help="write results.json and index.html here")
    args = p.parse_args(argv)

    cases = dataset.load(args.dataset)
    systems = [CompassSystem(name, **PRESETS[name]) for name in args.configs.split(",")]
    errors = dataset.validate(cases, systems[0].known_docs())
    if errors:
        print("dataset errors:\n  " + "\n  ".join(errors))
        return 2

    tuning = None
    if args.sweep:
        tuning = runner.sweep(cases, PRESETS[args.primary])
        best = tuning["best"]["params"]
        systems.append(CompassSystem("tuned", **PRESETS[args.primary], **best))
        print(f"sweep: best dev params {best} (objective {tuning['best']['objective']})")

    out = runner.run(cases, systems, args.dataset.name, tuning)
    out["primary"] = args.primary
    print(f"{'config':<14}" + "".join(f"{m:>11}" for m in ("hit@1", "mrr", "grounded", "abstain", "f.abstain", "safety")))
    for r in out["runs"]:
        s = r["summary"]
        print(f"{r['system']:<14}" + "".join(f"{s[m]:>11.3f}" for m in (
            "hit@1", "mrr", "grounded_answer_rate", "abstain_recall", "false_abstain_rate", "safety_routing")))

    failures = None
    if args.gate:
        primary = next(r for r in out["runs"] if r["system"] == args.primary)
        failures = gate.check(primary["summary"], args.gate)
        out["gate"] = failures
        print("GATE FAILED:\n  " + "\n  ".join(failures) if failures else f"gate passed for '{args.primary}'")

    if args.report:
        args.report.mkdir(parents=True, exist_ok=True)
        (args.report / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        (args.report / "index.html").write_text(report.render(out), encoding="utf-8")
        print(f"report -> {args.report / 'index.html'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
