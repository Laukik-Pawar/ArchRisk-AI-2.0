"""Run the whole final-project pipeline end to end (no API key needed).

  1. midterm pipeline: schema check, ground truth (2 apps), extraction scores,
     graphs, labels, composite, soft edges, blind runs     (run_all.py steps)
  2. schema check of the blind extractions of the two added systems
  3. ground truth and component catalogue for the three added systems
     (skipped with a note if their repositories are not next to the project)
  4. extraction scores for the added systems
  5. risk models: RandomForest, GCN, GIN, GraphGPS; leave-one-system-out,
     5 seeds x 31 test graphs per system                    (about 20 minutes)
  6. attention diagnostic, figures, and an example risk report made from an
     LLM extraction with a model that never saw that system (src/predict.py)
  7. design advice: evidence files, grounding check of the saved drafts
  8. fault-injection analysis and SME score, if those results exist
  9. the automated test suite

Options: --quick  (1 seed, 4 variants, short training, written to results/final_quick/;
                  a smoke test that leaves the reported results untouched)

LLM steps that need a key are separate scripts, see README.md:
  python src/gemini_runs.py, python src/gemini_runs_more.py, python src/advice.py draft
Docker step: python fault_injection/run_faults.py (see fault_injection/README.md)
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
PY = sys.executable
NEW_REPOS = ["../bank-of-anthos", "../DeathStarBench"]
OLD_REPOS = ["../microservices-demo", "../opentelemetry-demo"]


def step(title, cmd):
    print(f"\n=== {title}\n$ {' '.join(cmd[1:]) if cmd[0] == PY else ' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()

    if all(Path(r).exists() for r in OLD_REPOS):
        step("Midterm ground truth (2 apps)", [PY, "src/ground_truth.py", "--repo-ob", OLD_REPOS[0],
                                               "--repo-otel", OLD_REPOS[1]])
    else:
        print("\nNote: midterm app repositories not found next to the project; using the saved "
              "data/ground_truth/{online_boutique,astronomy_shop}.json")
    step("Schema check of the v1 extraction", [PY, "src/extractor.py", "--validate-only"])
    for step_args in (["src/evaluate_extraction.py"], ["src/build_graph.py"], ["src/anonymize.py"],
                      ["src/blind_runs.py"]):
        step("Midterm: " + step_args[0], [PY] + step_args)

    sys.path.insert(0, "src")
    import extractor
    print("\n=== Schema check of the blind extractions (all systems)")
    for f in sorted(Path("extracted_blind").glob("run*/*.json")):
        errs = extractor.validate(json.loads(f.read_text(encoding="utf-8")))
        print(f"  {f}: {'VALID' if not errs else errs}")
        if errs:
            raise SystemExit("invalid extraction")

    if all(Path(r).exists() for r in NEW_REPOS):
        step("Ground truth of the added systems", [PY, "src/ground_truth_more.py"])
        step("Component catalogue", [PY, "src/components.py"])
    else:
        print("\nNote: bank-of-anthos / DeathStarBench not found next to the project; using the "
              "saved ground truth and component catalogue (see README to clone them).")
    step("Extraction scores, added systems", [PY, "src/extraction_more.py"])
    exp = [PY, "-W", "ignore", "src/experiment.py"]
    exp += ["--seeds", "1", "--variants", "4", "--quick", "--out", "results/final_quick"] if a.quick else ["--seeds", "5", "--variants", "30"]
    step("Risk models (this is the long step)", exp)
    if not a.quick:
        step("Attention diagnostic", [PY, "-W", "ignore", "src/attention_diagnostic.py"])
    step("Figures", [PY, "-W", "ignore", "src/figures_final.py"])
    if not a.quick:
        step("Risk-tier check", [PY, "-W", "ignore", "src/tier_comparison.py"])
    step("Example: risk report for the Astronomy Shop from its LLM extraction",
         [PY, "-W", "ignore", "src/predict.py", "--extraction",
          "extracted_blind/run1/astronomy_shop.json", "--exclude", "astronomy_shop"]
         + (["--quick", "--name", "astronomy_shop_quick"] if a.quick else []))
    step("Advice evidence", [PY, "src/advice.py", "evidence"])
    for d in sorted(Path("results/final").glob("advice_draft_*.json")):
        system = d.stem.replace("advice_draft_", "")
        meta = json.loads(d.read_text(encoding="utf-8")).get("_drafted_by", "saved draft")
        step(f"Advice grounding check: {system}",
             [PY, "src/advice.py", "check", "--system", system, "--draft-file", str(d),
              "--source", meta])
    if Path("results/fault_injection.json").exists():
        step("Fault-injection analysis", [PY, "src/fault_analysis.py"])
    else:
        print("\nNote: results/fault_injection.json not found; run fault_injection/run_faults.py "
              "on a machine with Docker to add the real-failure check.")
    sheet = Path("results/final/sme_review.csv")
    if not sheet.exists():
        step("SME review sheet", [PY, "src/sme_review.py", "make"])
    elif any(r.split(",")[3].strip() for r in sheet.read_text(encoding="utf-8").splitlines()[1:]):
        step("SME review score", [PY, "src/sme_review.py", "score"])
    if Path("results/final/ai_review.csv").exists():
        step("AI-assisted review agreement (non-blind)", [PY, "src/ai_review.py"])
    step("Automated tests", [PY, "-m", "pytest", "-q", "tests"])
    print("\nDone. Results in results/ and results/final/, figures in figures/final/.")


if __name__ == "__main__":
    main()
