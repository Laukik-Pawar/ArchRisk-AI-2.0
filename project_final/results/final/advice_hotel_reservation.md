# Design advice: Hotel Reservation

Drafted by: a fresh Claude Opus 5.5 instance given only prompts/advice_prompt.md and the evidence file (Dec 10, 2026). Checked by `src/advice.py check` against `results/final/evidence_hotel_reservation.json`: 5 of 5 items grounded.

**memcached-rate** (make dependency optional): This cache is the riskiest component. The model predicts its failure takes down 17% of the other components (simulation says 14%), and 3 components fail with it: frontend, rate and search. A cache should speed things up, not be required, so rate should keep working when the cache is missing.
Evidence E2, E3 (grounded)

**mongodb-geo** (add redundancy): This datastore is rated high risk. The model predicts its failure takes down 16% of the other components (simulation says 14%), and 3 components fail with it: frontend, geo and search. A replica would let geo and search keep running if one copy of the data is lost.
Evidence E4, E5 (grounded)

**mongodb-rate** (add redundancy): This datastore is rated high risk. The model predicts its failure takes down 16% of the other components (simulation says 14%), and 3 components fail with it: frontend, rate and search. A replica would keep rate and search available when one copy fails.
Evidence E6, E7 (grounded)

**frontend** (add fallback or timeout): The frontend calls 8 other components directly and fails in every listed cascade, from rate, geo, attractions and reservation data stores and caches. Timeouts and fallbacks per call would let it show a partial page instead of failing completely when one backend is down.
Evidence E15, E3, E5, E7, E9, E11, E13 (grounded)

**consul** (monitor closely): Consul is called directly by 10 components, including frontend, search, rate, reservation and geo. That makes it a shared point that many services lean on, so its health should be watched closely to catch problems before they spread.
Evidence E14 (grounded)

**Summary.** The main risk sits in the data layer: single caches and datastores such as memcached-rate, mongodb-geo and mongodb-rate each take search and the frontend down with them when they fail. Because the frontend depends on so many services and fails in every cascade, any one of these data failures becomes a user-facing outage.
