# EM 626 Project 2: LLM + graph learning for system integration risk

Final-project version. The midterm ("first evidences") pipeline is unchanged
and still runs with `python run_all.py`. Everything added after the midterm
runs with `python run_final.py`.

## What it does

1. **Extraction.** An LLM reads a system's design documentation and lists its
   components and dependencies (JSON, schema-checked).
2. **Ground truth.** For every system, a true dependency graph is built from
   its deployment configs and, where configs are not enough, its source code.
   Every LLM graph is scored against it (precision, recall, F1).
3. **Graph and labels.** Directed graph, edge = consumer -> provider. Label =
   simulated failure impact using hard dependencies only: the share of other
   components that transitively depend on a component, after removing the
   dependencies that source code shows to be soft.
4. **Risk models.** A random forest on node features only (no graph), a
   2-layer GCN, GIN (an ablation) and GraphGPS (GIN + 4-head global attention,
   random-walk encoding). Node attributes exclude explicit graph metrics and target labels; GraphGPS also uses graph-derived structural encoding. Leave-one-system-out, 5 seeds.
5. **Risk tiers.** K-means on GraphGPS node embeddings (high, medium, low).
6. **Risk report for a new design.** `src/predict.py` takes a design
   document (or an existing extraction), builds the graph, and ranks every
   component with a GraphGPS model trained on the other systems.
7. **Design advice.** An LLM drafts plain-English advice from a numbered
   evidence file; a deterministic checker verifies supported citation and claim fields; it does not establish semantic correctness.
8. **Reality check.** A fault-injection kit stops each Astronomy Shop
   component (and switches on its built-in failure flags) and compares what
   really breaks with the predictions. Runs on a laptop with Docker.

## Systems

| System | Nodes / edges | LLM input | Answer key |
|---|---|---|---|
| Online Boutique (Google) | 12 / 16 | README architecture table | Kubernetes manifests (`*_ADDR`) |
| OpenTelemetry Astronomy Shop | 21 / 37 | main README + 16 service READMEs | compose files + `.env` |
| Bank of Anthos (Google) | 9 / 12 | README architecture table + 9 service READMEs | Kubernetes manifests, checked against each service's code |
| DeathStarBench Social Network | 26 / 33 | README + the architecture **diagram** (image) | docker-compose + each service's code (`config_json[...]`, Thrift clients) |
| DeathStarBench Hotel Reservation | 23 / 31 | none (no design document) | docker-compose + code (`srv-*` clients, config keys) |

Commits: microservices-demo `c7cb6d5`, opentelemetry-demo `e22afe5`,
bank-of-anthos `db35fea`, DeathStarBench `6ecb097`.

Hotel Reservation has no architecture text, so it is used for the risk models
only (training and testing), not for extraction.

## Headline results

Risk models, held-out systems (mean over 5 systems, mean ± sd over 5 seeds,
31 test graphs per system: the true graph plus 30 variants):

| Method | Spearman | Top-5 overlap | MAE |
|---|---|---|---|
| Composite formula (heuristic) | 0.22 ± 0.02 | 0.26 | n/a |
| In-degree count (heuristic) | 0.72 ± 0.01 | 0.52 | n/a |
| Random forest, no graph | 0.24 ± 0.06 | 0.29 | 0.147 |
| GCN | 0.68 ± 0.02 | 0.44 | 0.105 |
| GIN (GraphGPS without attention) | 0.81 ± 0.02 | 0.53 | 0.113 |
| GraphGPS | 0.86 ± 0.02 | 0.59 | 0.089 |

Extraction of the two added systems (3 blind Claude runs each): Bank of
Anthos edge F1 1.00; Social Network edge F1 0.42 (precision 0.34, recall
0.54; 0.69 if direction is ignored), because the diagram shows nine
components that are not deployed and draws several calls in the opposite
direction.

All numbers: `results/final/summary.json`, `results/extraction_more.json`.

## Streamlit frontend (interactive demo)

From `project_final/`, with the project dependencies installed:

```powershell
python -m pip install streamlit
python -m streamlit run app.py
```

Open http://localhost:8501. The dashboard provides four pages:

| Page | Features |
|---|---|
| Architecture explorer | Five benchmark systems, saved seed-0 held-out GraphGPS predictions, network figures and saved advice |
| New design analysis | Select a saved extraction or upload JSON or a Markdown/text design document; run the actual prediction pipeline and download the risk CSV |
| Research results | Saved full-training model comparisons and extraction overview |
| Fault injection | Saved observed journey impact and correlations from the Docker experiment |

For a new design, select **None** as the excluded benchmark; for a known benchmark, exclude that system from training. Quick demo training uses two variants and five epochs, not the full benchmark protocol. The frontend saves new predictions under unique `ui_*` names in `results/predictions/` and `figures/predictions/`.

Saved results and JSON-based analysis require no API key. Live document extraction requires a local `.env` (copy `.env.example`), with `LLM_PROVIDER`, `LLM_MODEL` and the corresponding provider API key. Use a model available to your key. Never commit secrets or upload confidential documents: live extraction sends document text to the configured provider. Fresh advice generation remains a separate CLI operation; the dashboard displays saved advice. Fault injection is displayed from saved evidence, not executed by the dashboard.

The frontend is a local demonstration interface; runtime verification is pending.

## How to run it

### 1. Set up (once)

Folder layout: the project and the four app repositories side by side.

```bash
mkdir em626 && cd em626
git clone https://github.com/GoogleCloudPlatform/microservices-demo.git
git clone https://github.com/open-telemetry/opentelemetry-demo.git
git clone https://github.com/GoogleCloudPlatform/bank-of-anthos.git
git clone https://github.com/delimitrou/DeathStarBench.git
(cd microservices-demo && git checkout c7cb6d5)
(cd opentelemetry-demo && git checkout e22afe5)
(cd bank-of-anthos && git checkout db35fea)
(cd DeathStarBench && git checkout 6ecb097)
# put the project folder here: em626/project, em626/microservices-demo, ...
cd project
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Install Graphviz so the `dot` command works (Windows installer from
graphviz.org, `brew install graphviz`, or `sudo apt install graphviz`). With
a portable Graphviz folder on Windows, put its `bin` folder on PATH first,
for example in PowerShell:
`$env:PATH = "..\tools\Graphviz-16.1.0-win64\bin;" + $env:PATH`.

All files are read and written as UTF-8, so the scripts behave the same on
Windows, macOS and Linux.

The repositories are only needed to rebuild the ground truth from scratch.
Without them the scripts use the saved `data/ground_truth/*.json` and say so.

### 2. Run everything

```bash
python run_final.py            # about 20 minutes (the model training)
python run_final.py --quick    # under a minute; smoke test, writes to results/final_quick/
```

It runs the midterm pipeline, scores all extractions, rebuilds ground truth
and the component catalogue, trains and evaluates the models, makes the
figures, makes an example risk report, checks the saved advice drafts, and
runs the tests. Latest reported local run: 82 passed, 5 skipped. Quick mode trains reduced models separately but downstream analyses use saved full-run results.
Seeds are fixed. Results can differ in the last digit on another machine or
PyTorch version.

### 3. Risk report for a design document

```bash
python src/predict.py --extraction extracted_blind/run1/astronomy_shop.json --exclude astronomy_shop
python src/predict.py --doc path/to/your_design.md --name your_system   # needs an API key, see step 4
```

Writes `results/predictions/<name>.csv` (rank, predicted impact, risk tier,
simulated impact on the extracted graph) and `figures/predictions/<name>.png`.
`--exclude` leaves that system out of training, so the model has never seen it.

### 4. Steps that need an API key (optional)

Keys go in `.env` (copy `.env.example`) or in the terminal session only,
never in a file you share.

```powershell
$env:GEMINI_API_KEY="your-key"; python src/gemini_runs_more.py   # Gemini on the two added systems
python src/advice.py draft --system astronomy_shop               # advice via LLM_PROVIDER / LLM_MODEL
```

`src/gemini_runs.py` (midterm) has already been run: `results/gemini_runs.json`.

### 5. Real fault injection (needs Docker)

See `fault_injection/README.md`. Then `python src/fault_analysis.py`.

### 6. Saved empirical and supplementary evaluation

```bash
python src/fault_analysis.py
python src/ai_review.py
python -m pytest -q tests
```

The original fault evidence is committed. The Astronomy Shop experiment tested 21 component outages and nine feature flags, with all 12 baseline journeys passing. Hard-edge simulation achieved Spearman 0.556 against observed journey impact, GIN 0.449 and GraphGPS 0.435. These measure a different target from simulated structural labels.

The non-blind AI assessment covers 33 components. GraphGPS agreement was 57.58% (kappa 0.347, macro F1 0.509); structural simulation agreement was 51.52% (kappa 0.221, macro F1 0.397). This is supplementary agreement, not independent expert validation. Comparison tiers are a saved snapshot.

Independent human SME review and arbitrary repository scanning are out of scope. The optional SME script is retained for future research, not called by the final runner. See [FINAL_FINDINGS.md](FINAL_FINDINGS.md).

## Layout

```
app.py                      Streamlit demonstration dashboard
data/docs/                  design documents given to the LLM (text, one diagram)
data/ground_truth/          true graphs (5 systems)
data/components/            node attributes the models may use (no graph metrics)
data/soft_dependencies.json 13 code-verified soft edges (Astronomy Shop)
prompts/                    extraction and advice prompts, prompt log
extracted/                  v1 extraction (midterm)
extracted_blind/            blind extractions: 3 runs x 4 systems + 3 name-blind
extracted_api/              Gemini extractions
src/                        all pipeline components (see prompts/prompts_log.md)
fault_injection/            Docker fault-injection kit + instructions
tests/                      automated tests (pytest)
results/, results/final/    metrics, predictions, tiers, advice, summaries
figures/, figures/final/    pipeline diagram and charts
validation_log.md           test inputs, expected vs actual, fixes
```

## Main source files added for the final

| File | Stage |
|---|---|
| `src/ground_truth_more.py` | ground truth for the three added systems |
| `src/extraction_more.py` | scores their blind extractions (incl. direction-agnostic recall) |
| `src/gemini_runs_more.py` | Gemini runs on the added systems (text + image) |
| `src/components.py` | node attributes: type, stateful, interfaces, description |
| `src/risk_data.py` | graphs, variants, hard-edge labels, leakage-free features |
| `src/risk_models.py` | random forest, GCN, GIN, GraphGPS, training loop |
| `src/experiment.py` | leave-one-system-out evaluation, tiers, end-to-end test |
| `src/attention_diagnostic.py` | why GraphGPS attention came out uniform |
| `src/figures_final.py` | final figures |
| `src/advice.py` | evidence files, LLM advice drafting, grounding check |
| `src/predict.py` | risk report for a new design document or extraction |
| `src/tier_comparison.py` | embedding tiers vs tiers from the predicted score |
| `src/fault_analysis.py` | compares real outages with predictions |
| `src/ai_review.py` | supplementary non-blind AI agreement |
| `src/sme_review.py` | optional future human review tooling |
| `fault_injection/run_faults.py` | stops components / flips failure flags on the real shop |
| `run_final.py` | runs everything end to end |

## Completed Gemini extraction comparison

Gemini `gemini-3.8-flash` completed three validated runs each on Bank of Anthos and Social Network, using the original extraction prompt. Bank of Anthos edge F1 was 1.000 in every run; Social Network edge F1 was 0.024, 0.025 and 0.453 (mean 0.167, sample SD 0.247). Social Network mean precision was 0.149 and recall 0.192; pairwise edge Jaccard was 0.155. Claude mean edge F1 on these systems was 1.00 and approximately 0.42, respectively. Naming mismatches (e.g. `compose_post` versus `compose-post-service`) contribute to the strict matching errors alongside diagram/deployment discrepancies. These are conditional results for validated extractions; API and schema failures required retries and were not counted as scored runs. No alias-aware re-scoring has been performed. See `project_final/results/gemini_runs_more.json` from the repository root.

## Missing-node and dependency sensitivity (Astronomy Shop)

The original midterm extraction recovered 19 of 21 reference nodes (90.48% coverage) and 28 of 37 edges (precision 1.000, recall 0.757, F1 0.862). Seven of the nine omitted edges involved flagd; the other two targeted flagd-ui and image-provider. No invented edges were found under the existing canonical-name mapping.

Using the final hard-edge impact definition, we compared the complete reference, its induced subgraph after removing the two omitted nodes, and the original extraction. All shared-node comparisons use the same 19 components.

| Metric | Full reference | Reduced reference | Original extraction |
|---|---:|---:|---:|
| Shared-node Spearman vs reference | 1.000 | 1.000 | 0.979 |
| MAE vs reference | 0 | 0.01579 | 0.02047 |
| MAE with fixed denominator of 20 | 0 | 0 | 0.00526 |
| Tie-aware top-five Jaccard | 1.000 | 1.000 | 1.000 |
| Spearman vs observed failures (19 nodes) | 0.530 | 0.530 | 0.488 |

Removing the two nodes alone preserved all remaining hard-edge ancestor counts. Changing the denominator from 20 to 18 inflated nonzero scores by 11.11% relative; the fixed-denominator error was zero. The original extraction introduced additional reachability error. The 0.979 result uses the final hard-edge definition and is not an exact reproduction of the earlier midterm ranking metric.

Both omitted nodes had structural impact 0.10 and each caused one of 12 tested journeys to fail (observed impact 0.0833): flagd-ui affected flag administration and image-provider affected product image retrieval. The complete reference's correlation with observed impact across all 21 nodes was 0.556. Perfect shared-node ranking therefore does not establish complete coverage or functional validity. Observed impact measures the tested journeys, not production outage probability.


Reproduce from project_final with the original midterm repository cloned alongside it as ../midterm_research:

```powershell
python src/missing_node_analysis.py
python src/midterm_comparison.py
python src/plot_missing_nodes.py
```

Evidence: [comparison results](results/final/midterm_comparison.json), [component-level CSV](results/final/midterm_comparison.csv).
