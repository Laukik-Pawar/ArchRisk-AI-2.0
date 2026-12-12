# Design advice: Bank of Anthos

Drafted by: a fresh Claude Opus 5.5 instance given only prompts/advice_prompt.md and the evidence file (Dec 10, 2026). Checked by `src/advice.py check` against `results/final/evidence_bank_of_anthos.json`: 4 of 4 items grounded.

**ledger-db** (add redundancy): ledger-db is the riskiest component. In simulation its failure takes down 62% of the other components (the model predicts 34%), rated high risk. 5 components fail with it, including frontend, and 3 services call it directly, so a standby copy would protect most of the system.
Evidence E2, E3, E15 (grounded)

**accounts-db** (add redundancy): accounts-db is the second high-risk datastore. In simulation its failure takes down 50% of the other components (the model predicts 24%). 4 components fail with it: contacts, frontend, loadgenerator and userservice. A replica removes this single point of failure.
Evidence E4, E5 (grounded)

**frontend** (add fallback or timeout): frontend calls 5 components directly and goes down whenever any of balancereader, userservice, contacts or transactionhistory fails. Timeouts and fallbacks on these calls would let it degrade gracefully instead of failing completely when one backend service is unavailable.
Evidence E14, E7, E9, E11, E13 (grounded)

**balancereader** (add redundancy): balancereader is the riskiest service, rated medium risk. In simulation its failure takes down 38% of the other components (the model predicts 18%), and 3 components fail with it: frontend, ledgerwriter and loadgenerator. Running extra instances lowers the chance of that cascade.
Evidence E6, E7 (grounded)

**Summary.** The main risk sits in the two shared datastores, ledger-db and accounts-db, which are both rated high risk and whose simulated failures take down 62% and 50% of the other components. Because frontend calls 5 components directly, almost any failure behind it reaches users.
