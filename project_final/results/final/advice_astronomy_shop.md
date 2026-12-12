# Design advice: Astronomy Shop

Drafted by: a fresh Claude Opus 5.5 instance given only prompts/advice_prompt.md and the evidence file (Dec 10, 2026). Checked by `src/advice.py check` against `results/final/evidence_astronomy_shop.json`: 5 of 5 items grounded.

**astronomy-db** (add redundancy): This datastore is the largest single point of failure in the evidence. In simulation its failure takes down 30% of the other components (the model predicts 45%), and 6 components fail with it, including checkout, frontend and product-catalog. A standby copy with failover would keep the shopping path running.
Evidence E4, E5 (grounded)

**valkey-cart** (add redundancy): If this cart cache fails, cart, checkout, frontend, frontend-proxy and load-generator fail with it, which is 25% of the other components in simulation. A cache should not be able to stop checkout, so a second copy that can take over is worth the cost.
Evidence E6, E7 (grounded)

**quote** (add fallback or timeout): A quote failure spreads through shipping to checkout, frontend, frontend-proxy and load-generator: 5 components, 25% of the others in simulation. Callers should give up after a short timeout and use a default quote, so shipping and checkout keep working instead of failing together.
Evidence E8, E9 (grounded)

**product-catalog** (add redundancy): product-catalog is called directly by checkout, frontend and recommendation, and its failure takes 5 components down with it, 25% of the others in simulation. Running more than one instance lowers the chance that one fault removes the catalog from all three callers at once.
Evidence E10, E11, E19 (grounded)

**flagd** (make dependency optional): Source code shows 11 of the 12 direct callers of this config service keep working if it fails, but frontend-proxy and load-generator still fail with it. The model's 72% overstates the risk (simulation: 10%). Making the frontend-proxy link soft, like the others, would remove the remaining hard path.
Evidence E2, E3, E15, E21 (grounded)

**Summary.** The main risk sits in the shared datastore, cache and services behind the shopping path: in simulation an astronomy-db failure takes down 30% of the other components, and valkey-cart, quote and product-catalog each take down 25%. Every one of these failures reaches checkout, frontend and frontend-proxy, so a single outage in any of them can disable the user-facing path.
