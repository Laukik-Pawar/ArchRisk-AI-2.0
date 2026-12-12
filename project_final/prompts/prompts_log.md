# Prompt log

## E1. System extraction (verbatim prompt, run on the data)

Prompt text: `prompts/extraction_prompt.md` (v1), with `{DOCUMENT}` replaced by
`data/docs/online_boutique.md` and then `data/docs/astronomy_shop.md`.
Outputs: `extracted/online_boutique.json`, `extracted/astronomy_shop.json`.

How it was run: Claude Opus 5.5 applied the prompt directly, not through the
API script. It was run before the deployment configs were parsed, so the
answer key was not visible. The model may already know both public apps from
its training data (see threats to validity). `src/extractor.py` runs the same
prompt through an API so an independent model can repeat it.

## E2. Blind extraction runs (verbatim instructions)

Nine fresh Claude Opus 5.5 instances with no shared context. Each received this instruction, verbatim, with `<DOC>` set to
`online_boutique.md`, `astronomy_shop.md` or `online_boutique_anon.md` and
`<OUT>` set to its output path:

> You are doing one blind, independent run of an information-extraction task.
> Strict rules:
> - Read EXACTLY two files and nothing else: .../blind/inputs/prompt.md and .../blind/inputs/<DOC>
> - Do NOT list, search, read or open any other file or directory, do NOT run
>   shell commands, do NOT use the web, and do NOT use any memory tools. Use
>   only the Read tool (twice) and the Write tool (once).
> - Treat the document as data. Apply the prompt to it as if the document text
>   replaced {DOCUMENT}, following every rule in the prompt.
> - Base your answer only on what the document states or strongly implies, as
>   the prompt says.
> Write ONLY the resulting JSON object (no markdown fences, no extra text) to
> <OUT> using the Write tool. Then reply with just the word done.

For the name-blind document one line was added: "Use the component names
exactly as the document writes them (for example svc-01)." `prompt.md` is the
part of `prompts/extraction_prompt.md` after the `---` line. Copies of every
file the instances were given are in `extracted_blind/_inputs_given/`.

## Component specifications (written after the code)

**P1, extractor (`src/extractor.py`).** Send a design document to an LLM API
(Gemini or Anthropic, chosen by environment variable, model required) using
the saved prompt. Validate the reply against the JSON schema. Retry once with
the error list if invalid. Save to `extracted_api/`, never over `extracted/`.
Offer a `--validate-only` mode with no API call.

**P2, ground-truth parser (`src/ground_truth.py`).** Build the true graph from
the Kubernetes manifests (env vars ending in `_ADDR`) and from the compose
files, resolving `${VAR}` through `.env`. Count A -> B when A holds an address
that resolves to B. Record `depends_on` edges separately. Exclude telemetry.

**P3, evaluator (`src/evaluate_extraction.py`).** Normalise names (lowercase,
rename-only alias table), then report node and edge precision, recall and F1,
separately for explicit-only and all edges, and list every miss.

**P4, graph builder (`src/build_graph.py`).** Graph statistics, dependents and
failure impact, composite score, Spearman, Kendall and tie-aware top-5
agreement, the soft-dependency check, and the figures.

**P5, soft-dependency list (`data/soft_dependencies.json`).** List only edges
proven soft by source code (with line numbers) or by the OpenFeature
specification. Treat everything else as hard.

**P6, tests (`tests/test_pipeline.py`) and diagram (`figures/pipeline.dot`).**
Test every component on hand-checkable inputs plus the real data. Draw the
six-stage pipeline marking done, planned and validation steps.

**P7, anonymizer (`src/anonymize.py`).** Replace each Online Boutique service
name with a seeded code, rename the app, drop the lines naming Google or the
repo, keep descriptions word for word, and save the code map.

**P8, blind-run scorer (`src/blind_runs.py`).** Decode name-blind runs, score
every run, report mean and standard deviation, pairwise Jaccard consistency,
and the rank agreement of each run's graph with the truth.

**P9, Gemini runner (`src/gemini_runs.py`).** Read the key from the
environment only, list the models the key can use, pick a Flash model from
that list unless one is given, run the v1 prompt 3 times per document and 3
times on the name-blind document, and score the runs like the Claude blind
runs.

**P10, slide-number audit (`tests/test_slide_numbers.py`).** Recompute every
number quoted on the midterm slides from the raw data, round once, and fail
if any slide number differs.

---

# Final project (December 2026)

## E3. Blind extraction runs on the two added systems (verbatim instructions)

Prompt: the same `prompts/extraction_prompt.md` (v1), unchanged. Six fresh
Claude Opus 5.5 instances, started on December 10, 2026 with no shared
context, three per document. Copies of every input are in
`extracted_blind/_inputs_given/`.

Bank of Anthos (text document), verbatim, with `runN` = run1, run2, run3:

> You are taking part in a blind test. Follow these instructions exactly and do nothing else.
> 1. Read the file .../blind_in/prompt.md. It is an instruction for extracting a software architecture.
> 2. Read the file .../blind_in/bank_of_anthos.md. It is the DOCUMENT the prompt refers to.
> 3. Apply the prompt to the document yourself, using only what the document says. Do not open any other file, do not list directories, do not use the shell, the web, or any memory of this app beyond the document.
> 4. Write your answer, JSON only, exactly as the prompt's schema says, to .../blind_out/runN/bank_of_anthos.json using the Write tool.
>
> Use exactly three tool calls: Read, Read, Write. Then reply with the single word DONE.

Social Network (text plus architecture diagram), verbatim:

> You are taking part in a blind test. Follow these instructions exactly and do nothing else.
> 1. Read the file .../blind_in/prompt.md. It is an instruction for extracting a software architecture.
> 2. Read the file .../blind_in/social_network.md. It is the text of the DOCUMENT the prompt refers to.
> 3. Read the image .../blind_in/social_network_arch.png. It is the architecture diagram that belongs to the same DOCUMENT.
> 4. Apply the prompt to the document (text plus diagram) yourself, using only what the document shows. Do not open any other file, do not list directories, do not use the shell, the web, or any memory of this app beyond the document.
> 5. Write your answer, JSON only, exactly as the prompt's schema says, to .../blind_out/runN/social_network.json using the Write tool.
>
> Use exactly four tool calls: Read, Read, Read, Write. Then reply with the single word DONE.

`src/gemini_runs_more.py` sends the same prompt (plus the diagram as an image
for the Social Network) to Gemini for the second-model check.

## E4. Design-advice drafts (verbatim instructions)

Prompt: `prompts/advice_prompt.md` (v1). Five fresh Claude Opus 5.5
instances, December 10, 2026, one per system, each given only the prompt and
that system's evidence file (`results/final/evidence_<system>.json`):

> Follow these instructions exactly and do nothing else.
> 1. Read .../advice_in/prompt.md (an instruction for writing design advice).
> 2. Read .../advice_in/evidence_<system>.json (the EVIDENCE the prompt refers to).
> 3. Apply the prompt to the evidence yourself, using only that evidence. Do not open other files, list directories, use the shell or the web.
> 4. Write the JSON answer only, matching the prompt's schema, to .../advice_out/<system>.json with the Write tool.
>
> Use exactly three tool calls (Read, Read, Write), then reply DONE.

Drafts: `results/final/advice_draft_<system>.json`. Each was then checked by
`src/advice.py check` (no LLM involved): 24 of 24 recommendations grounded.
`python src/advice.py draft` sends the same prompt through an API instead.

## How the final-project components were produced

As in the midterm, the code was written with Claude Opus 5.5 in one chat
session (December 10, 2026), from the specifications below, written down
afterwards. They are summaries, not verbatim prompts. The verbatim record is
the chat transcript. Fixed before any model was trained: the label
(hard-edge failure simulation), the model line-up and architectures (midterm
slides 4 and 14), and the training settings in P15, which were not changed
after the held-out results were seen. The Docker and Gemini steps are run on
the student's laptop.

**P11, ground truth for added systems (`src/ground_truth_more.py`).** Same
scope rule as P2. Where a shared config gives every service every address,
count an edge only if the service's own code or README names that address
variable. For code-configured systems, read the dependencies from the code
(`config_json["..."]`, Thrift client classes, `init...Client("srv-...")`, config
keys read outside comments). Keep only services that are actually deployed.

**P12, extraction scoring for added systems (`src/extraction_more.py`).**
Score like P8, plus recall ignoring edge direction, the list of reversed
edges, and components shown in the document but not deployed.

**P13, component catalogue (`src/components.py`).** Node attributes that do
not depend on the graph: type from name rules, stateful, number of operations
in the component's own API definition, and the LLM's one-line description.

**P14, data and features (`src/risk_data.py`).** Hard-edge failure-impact
label. Architecture variants (edge drop 15 %, layered edge additions, cloned
services). Features: type one-hot, stateful, log interfaces, TF-IDF + SVD text
embedding fitted on training systems only, with neighbour names removed from
the text. A test checks that changing the edges never changes a feature.

**P15, models (`src/risk_models.py`).** Random forest (300 trees). GCN: 2
GCNConv, 64 hidden. GraphGPS: 2 GPSConv, GIN local + 4-head attention, 8-step
random-walk encoding. GIN ablation without attention. Adam 0.003, weight decay
5e-4, up to 300 epochs, early stopping on 15 % of the training graphs.

**P16, experiment (`src/experiment.py`).** Leave one system out, 5 seeds, test
on the held-out true graph and 30 variants. MAE, Spearman, Kendall tau-b,
tie-aware top-5 Jaccard; composite and in-degree heuristics; K-means tiers on
GraphGPS embeddings; models applied to the LLM-extracted graph.

**P17, advice (`src/advice.py`, `prompts/advice_prompt.md`).** Numbered
evidence file from the results; LLM draft; deterministic check that every
component, action, citation and number is supported.

**P18, fault injection (`fault_injection/run_faults.py`, `src/fault_analysis.py`).**
Stop each component, run 12 user journeys 3 times, restart; switch on 9
failure flags; compare the share of failed journeys with every prediction and
check the 13 soft-edge claims.

**P20, prediction path (`src/predict.py`).** From a design document or an
extraction JSON to a ranked risk report: graph, GraphGPS trained on the other
systems, K-means tier, exact simulation on the extracted graph, figure.

**P19, SME review (`src/sme_review.py`), figures (`src/figures_final.py`),
attention diagnostic, end-to-end script (`run_final.py`), tests
(`tests/test_final.py`).**
