# Validation log

| # | Component | Test input | Expected | Actual | Fix |
|---|---|---|---|---|---|
| 1 | extractor schema check | both saved extraction JSONs | VALID | VALID (12 / 16 and 19 / 28) | none |
| 2 | extractor schema check | 8 broken variants (duplicate id, bad type, bad stateful, unknown node, self-loop, duplicate edge, bad evidence, long reason) | each rejected | each rejected (automated tests) | none |
| 3 | ground-truth parser | Online Boutique manifests | 11 deployments + redis-cart | 12 nodes, 16 edges | frontend also points to `shoppingassistantservice`, not deployed in the base manifests. Left out and noted. |
| 4 | ground-truth parser | Astronomy Shop `compose.yaml` only | kafka, accounting, fraud-detection present | missing | They live in `compose.full.yaml`. Parser merges both files. |
| 5 | ground-truth parser | Astronomy Shop address variables | real call wiring | 21 nodes, 37 edges | `depends_on` adds 4 startup-only edges (e.g. frontend -> quote). Kept separate: startup order is not a runtime call. |
| 6 | ground-truth parser | `valkey-cart:6379`, `http://frontend-proxy:8080` | match only the full name | correct (automated tests) | none |
| 7 | evaluator | extracted vs true names | `valkey` matches `valkey-cart` | counted as a miss at first | Added a rename-only alias table and lowercasing. |
| 8 | graph builder | Astronomy Shop true graph | a DAG | one cycle: frontend-proxy <-> load-generator | Real (the proxy serves the Locust UI, the load generator sends traffic through the proxy). Longest chain computed on the condensation graph. |
| 9 | graph builder | top-5 comparison | 5 nodes | several nodes tie at the 5th score | Top-5 now includes all ties; agreement reported as Jaccard overlap, plus Kendall tau-b. |
| 10 | graph builder | flagd impact, extracted vs true | comparable numbers | 0.50 vs 0.60 used different denominators (18 vs 20) | Compare dependent counts instead: 9 vs 12. |
| 11 | extractor API path | Anthropic SDK v2.6.0 signature | accepts `temperature` | it does not; the call would have failed | Removed `temperature` for Anthropic. Model name now required (no guessed default). Found by inspecting the installed SDK, not by a live call. |
| 12 | label assumption | flagd and checkout source + OpenFeature spec | all dependencies hard | 13 edges are soft (spec 1.4.10 default values; checkout logs email and Kafka failures and still returns the order) | Added `data/soft_dependencies.json` and a hard-only impact check. |
| 13 | slides | statement about missed nodes | accurate | claimed flagd-ui has no README; it has one, we did not include it | Corrected; input selection now stated in the README. |
| 14 | figures | rendered PNGs | readable labels | legend covered a label; two scatter labels overlapped | Moved legend, added label nudging. |
| 15 | extractor API path | real Gemini and Anthropic SDKs, network simulated | requests carry the model, prompt, temperature 0 (Gemini) and JSON mode; replies parse and validate | as expected (2 tests) | Tests first failed: the SDKs now use `httpx2`, not `httpx`. Switched the test transport to `httpx2`. |
| 16 | blind extraction | 9 fresh Claude instances given only prompt + one doc | valid JSON | 9 / 9 valid, each used exactly 3 tool calls | none |
| 17 | evaluator | blind Astronomy runs | no invented edges | every run adds load-generator -> frontend | The doc says browser users run "against the frontend"; the config routes traffic through frontend-proxy. Kept as an error under strict scoring and explained. |
| 18 | v1 vs blind | Astronomy edge recall | similar | v1 0.76, blind 0.65 to 0.73 | v1 had seen the repos' folder names before extracting. Blind runs are now the headline numbers. |
| 19 | anonymizer | name-blind Online Boutique doc | no service names left, descriptions unchanged | 0 leaks (automated tests) | none |
| 20 | Gemini runner | whole script through the real google-genai SDK, network simulated; fake model replies with the v1 JSON | picks a plain Flash model from the listed models, 3 calls per run, scores match v1 (Astronomy recall 0.757), key never written to disk | as expected (2 tests) | The Gemini endpoint is blocked from the build environment, so the live run is done on the student's laptop. |
| 21 | soft-dependency list | Kafka entry vs `src/checkout/main.go` | wording matches code | said "asynchronously"; the send is not in a goroutine, checkout waits for Kafka's answer or the request deadline | Reworded: the order still returns, but a Kafka outage can delay it. Line numbers re-checked. |
| 22 | slides | every quoted number, recomputed from raw data | slide = data | slide 12 said Spearman 0.67; raw value 0.6649 (rounded twice: 0.665 then 0.67) | Fixed to 0.66. Added `tests/test_slide_numbers.py` (9 tests) so every slide number is checked on each run. |
| 23 | whole pipeline | fresh clones of both apps at the pinned commits, project unzipped into a new folder, all outputs deleted, `python run_all.py` | same results | all 8 result and ground-truth files byte-for-byte identical | none |
| 24 | graph-model module | GCN and GraphGPS in PyTorch Geometric, to be initialised on the real graphs | runs | PyTorch could not be installed here: the Linux package needs several GB of NVIDIA GPU libraries that the network would not deliver, and the CPU-only download site is blocked | Model code removed from the midterm package so nothing unrun is shipped. Architectures stay a planned design (shown in the pipeline diagram); building them is the first post-midterm task, on a laptop where `pip install torch torch_geometric` works. |
| 25 | whole pipeline | second fresh rebuild compared byte for byte | identical files | `graph_stats.json` listed the one cycle from a different starting node (networkx's start depends on Python's per-run string hashing) | Cycles now stored in a fixed order. Output identical under PYTHONHASHSEED 0, 1 and 12345. Added a test. |
| 26 | whole midterm pipeline | project copied from the student's laptop, apps re-cloned at the pinned commits, `python run_all.py` | 54 passed, same results | 54 passed; all result files identical except Windows line endings | none. (Note: the slide 6 count of 54 tests was right.) |
| 27 | Bank of Anthos ground truth | Kubernetes manifests | one edge per real call | a shared ConfigMap gives frontend and ledgerwriter all 5 API addresses | Edge kept only if the service's own code or README names the variable: ledgerwriter uses only BALANCES_API_ADDR. Test added. |
| 28 | Bank of Anthos ground truth | `jdbc:postgresql://ledger-db:5432/postgresdb` | host `ledger-db` | ledger-db had no users (parsed host `postgresql`) | Host parser now takes the part after the last `//` and `@`. 4 parsing tests. |
| 29 | Social Network ground truth | docker-compose + `src/*Service` code | deployed services only | `WriteHomeTimelineService` has code but is not deployed; `media-memcached` is deployed but no code uses it | Left out / kept as an isolated node, as the deployment says. |
| 30 | Hotel Reservation ground truth | `cmd/attractions/main.go` | attractions -> memcached? | the memcached lines are commented out | Config keys read only outside comments. Test added. |
| 31 | blind extraction, added systems | 6 fresh Claude instances (3 per document), prompt + document only | valid JSON | 6 / 6 valid | none |
| 32 | evaluator, Social Network | diagram-based extraction | name matches | diagram names (`nginx`, `user-tag`, `read-home-timeline`) differ from deployment names | Rename-only aliases added. Components that exist only in the diagram (search, index0-n, rabbitmq, recommender, load-balancer, write-home-timeline, social-graph-memcached) stay unmatched and count as errors. |
| 33 | evaluator, Social Network | true calls vs diagram arrows | same direction | 5 true edges drawn reversed (e.g. the diagram shows text -> compose-post; the code calls compose-post -> text) | Kept strict scoring; added direction-agnostic recall (0.54 -> 0.69) to separate direction errors from misses. |
| 34 | features | LLM descriptions such as "queried by the product catalog service" | no neighbour information in inputs | descriptions can name neighbours | Names of all other components are removed from the text before embedding. Test: changing the edges never changes any feature. |
| 35 | graph models | PyTorch + PyTorch Geometric | installs | installed from PyPI (2.15.0, PyG 2.8.1); runs on CPU | Resolves midterm entry 24. |
| 36 | GraphGPS attention | attention-based ranking | varies by node | every node received exactly 1/N attention in all 25 runs | Diagnostic (`src/attention_diagnostic.py`): with weight decay 5e-4 the query and key weights shrink to zero, so attention became a uniform average over all nodes. Without weight decay it is not uniform but attention received does not track risk (Spearman -0.38). Main results not changed; reported as a finding. |
| 37 | figures | model comparison chart | readable | value labels overlapped error bars; MAE panel had misplaced labels | Shared y-axis, labels placed after the error bar, n/a shown for heuristics. |
| 38 | advice checker | hand-made drafts with an invented number, unknown component, bad action, no citation | each flagged | each flagged (test) | none |
| 39 | advice drafts | 5 fresh Claude instances, prompt + evidence only | grounded | 24 / 24 recommendations grounded | none |
| 40 | fault-injection kit | the 12 journeys against a local fake server; both `docker compose ps` JSON formats | correct URLs and bodies; states parsed | as expected | Not run against the real shop here (no Docker in the build environment). Runs on the student's laptop. |
| 41 | end-to-end script | `python run_final.py --quick` | runs every stage, leaves reported results untouched | every stage ran; tests passed; every reported result file byte-identical before and after, except the advice reports (only their 'drafted by' line changed) | Quick mode writes its model results to `results/final_quick/` via the new `--out` option. |
| 42 | reproducibility | experiment re-run for seed 0 | same numbers | all 930 rows (31 graphs x 5 systems x 6 methods) identical, difference 0.0 | none |
| 43 | portability (Windows) | every file read or write in the code | UTF-8 everywhere | 104 calls used the system default encoding (cp1252 on Windows), which can fail on characters such as "→" in LLM text | All `read_text` / `write_text` calls now pass `encoding="utf-8"` (also in the midterm files; no logic changed). |
| 44 | prediction path | `src/predict.py` on the Astronomy Shop blind extraction, model trained without the Astronomy Shop | ranked risk report + figure | 19 components ranked; datastore and flagd on top; report and figure written | New component so the final system can analyse a new design, not only evaluate. Test added. |
| 45 | fresh copy, laptop layout | zip unpacked next to the two midterm app folders only, `python run_final.py --quick` | every stage runs, missing repos handled | all stages ran; 86 passed, 1 skipped (needs the added repos); reported results unchanged except one anti-aliased pixel in a midterm figure | none |
| 46 | secrets | scan of every file for API-key patterns (Google, Anthropic, OpenAI) and `.env` files | none | none; only `.env.example` with empty values and a fake key inside one test | none |
| 47 | risk tiers | K-means tiers vs tiers of the simulation label | a high tier of about the right size | embedding tiers call about half of all components "high" (label: about a quarter) | Kept as reported (method fixed on the midterm slides). `src/tier_comparison.py` adds tiers from the predicted score alone: same agreement (ARI 0.43 vs 0.44), fewer components called high, lower recall of the true high tier. Both reported. |

## Known limitations (still open)

- The label is a simulation. Only 13 soft edges (Astronomy Shop) are verified
  from code; every other edge in every system is treated as hard. The
  fault-injection kit is the check, and it has to be run on a laptop.
- The exact simulation is cheap and available whenever the graph is known, so
  the learned models do not replace it. On the LLM-extracted graphs the
  simulation (Spearman 0.96 on the Astronomy Shop) beats every model (GraphGPS
  0.68). The models matter for what the graph alone cannot show, which needs
  labels from real failures.
- The models cannot see whether an edge is soft: GraphGPS predicts 72 % impact
  for flagd while the hard-edge label is 10 %. An extractor that also outputs
  edge strength is the fix proposed in the midterm.
- Five systems, all small demo apps; variants are synthetic perturbations of
  them, so the 31 test graphs per system are not independent systems.
- Claude may know these public apps from training data. Gemini runs exist for
  the two midterm apps only; `src/gemini_runs_more.py` adds the other two.
- Interface counts come from API definitions that exist for services only;
  datastores, queues and UIs get 1.
- The SME review sheet has to be filled in by the student.
