# Final empirical findings

The supplied Astronomy Shop experiment reported 21 component outages and nine feature-flag scenarios, with all 12 baseline journeys passing. Observed impact is the fraction of tested journeys failing, not production outage probability.

Reported Spearman correlations with observed impact: hard-edge simulation 0.556, GIN 0.449, GraphGPS 0.435, composite 0.414, in-degree 0.385, all-edge simulation 0.341, GCN 0.224, Random Forest -0.064. These are reported results; raw evidence must be committed and correlations reproduced locally before treating this as a reproducible release.

The supplemental AI review is non-blind and subjective. It is not an independent human SME assessment. Run python src/ai_review.py from project_final to compute agreement with the saved comparison tiers. Verify the snapshot tiers against current model outputs before interpreting results. Keep sme_review.csv separate.

Structural reachability and functional impact are distinct targets. The reported experiment motivates journey-aware labels, explicit dependency semantics and gateway roles. Do not claim GraphGPS outperformed hard-edge simulation on real outages.

## Remaining verification
- Preserve original local fault_injection.json and fault_analysis.json.
- Run the full test suite and reproduce fault analysis from the raw evidence.
- Obtain independent human ratings without revealing model predictions.
