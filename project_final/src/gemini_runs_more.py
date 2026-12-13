"""Second-model check for the two systems added after the midterm.

Runs the same v1 extraction prompt through Gemini three times on the Bank of
Anthos document (text) and three times on the Social Network document (text
plus its architecture diagram, sent as an image), then scores every run the
same way as the Claude blind runs (src/extraction_more.py).

Usage (from the project folder, key only in the environment or in .env):
    Windows (PS)  : $env:GEMINI_API_KEY="your-key"; python src/gemini_runs_more.py
    macOS / Linux : GEMINI_API_KEY=your-key python src/gemini_runs_more.py
Add --model <name> to choose the model; without it the script picks a Flash
model from the list your key can use, like gemini_runs.py.

Outputs: extracted_api/<model>/run1..3/{bank_of_anthos,social_network}.json,
         results/gemini_runs_more.json
"""
import argparse
import json
import os
import time
from pathlib import Path

import blind_runs as br
import extraction_more as em
import extractor as ex
from gemini_runs import available_models, pick_model

DOCS = {"bank_of_anthos": ("data/docs/bank_of_anthos.md", None),
        "social_network": ("data/docs/social_network.md", "data/docs/social_network_arch.png")}


def call_gemini(client, model, prompt, image=None):
    from google.genai import types
    parts = [prompt]
    if image:
        parts.append(types.Part.from_bytes(data=Path(image).read_bytes(), mime_type="image/png"))
    r = client.models.generate_content(
        model=model, contents=parts,
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"))
    return r.text


def extract(client, model, key, out_dir, max_attempts=6):
    doc, image = DOCS[key]
    prompt = ex.build_prompt(doc)
    if image:
        prompt += "\n\nThe architecture diagram of this document is attached as an image."
    for attempt in range(1, max_attempts + 1):
        try:
            obj = ex.parse_json(call_gemini(client, model, prompt, image))
            errs = ex.validate(obj)
        except Exception as e:          # invalid JSON or a temporary API error
            errs = [f"{type(e).__name__}: {str(e)}"]
        if not errs:
            break
        print(f"    attempt {attempt}: {errs[:2]}")
        if attempt < max_attempts:
            time.sleep(min(120, 20 * 2 ** (attempt - 1)))
    else:
        raise RuntimeError(f"{key}: failed after {max_attempts} attempts")
    obj.update({"llm": model, "prompt": "prompts/extraction_prompt.md v1", "input": doc,
                "image": image, "attempts": attempt})
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, f"{key}.json").write_text(json.dumps(obj, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--sleep", type=float, default=5)
    ap.add_argument("--max-attempts", type=int, default=6)
    ap.add_argument("--fresh", action="store_true", help="Repeat even valid saved runs")
    a = ap.parse_args()
    if a.max_attempts < 1:
        ap.error("--max-attempts must be positive")
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("Set GEMINI_API_KEY first (see the usage lines at the top of this file).")
    client = ex.make_gemini_client()
    model = a.model or pick_model(available_models(client))
    print("Model:", model)
    res = {"model": model}
    for key in DOCS:
        folders = []
        for r in (1, 2, 3):
            out = f"extracted_api/{model}/run{r}"
            print(f"  {key} run {r}")
            saved = Path(out, f"{key}.json")
            valid = False
            if saved.exists() and not a.fresh:
                try:
                    obj = json.loads(saved.read_text(encoding="utf-8"))
                    valid = obj.get("llm") == model and not ex.validate(obj)
                except Exception:
                    pass
            if valid:
                print("    Reusing validated saved extraction")
            else:
                extract(client, model, key, out, a.max_attempts)
                time.sleep(a.sleep)
            folders.append(out)
        rows = []
        for f in folders:
            m = br.run_metrics(key, f)
            m["undirected_recall"], m["reversed_edges"] = em.undirected_recall(key, f)
            rows.append(m)
        res[key] = {"runs": rows,
                    "summary": {f: br.summary(rows, f) for f in
                                ["edge_precision", "edge_recall", "edge_f1", "undirected_recall",
                                 "rank_spearman_vs_truth"]},
                    "consistency": br.consistency(key, folders)}
        print(f"  {key}: {res[key]['summary']['edge_f1']}")
    Path("results/gemini_runs_more.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("Saved results/gemini_runs_more.json")


if __name__ == "__main__":
    main()
