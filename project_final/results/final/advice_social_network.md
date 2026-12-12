# Design advice: Social Network

Drafted by: a fresh Claude Opus 5.5 instance given only prompts/advice_prompt.md and the evidence file (Dec 10, 2026). Checked by `src/advice.py check` against `results/final/evidence_social_network.json`: 5 of 5 items grounded.

**user-mongodb** (add redundancy): This user datastore is the biggest single point of failure. In simulation its failure takes down 28% of the other components, and 7 components fail with it, including user-service, social-graph-service and nginx-thrift. A redundant copy keeps user data available when one instance goes down.
Evidence E4, E5 (grounded)

**user-memcached** (add fallback or timeout): A cache outage should not break the system, but here it does: in simulation its failure takes down 28% of the other components, and the same 7 components fail with it. Callers should time out quickly and carry on in a degraded mode instead of failing along with the cache.
Evidence E8, E9 (grounded)

**social-graph-service** (add fallback or timeout): The model predicts its failure takes down 42% of the other components (simulation: 16%), and 4 components fail with it, including nginx-thrift. It is called directly by 3 components, two of which the design document does not mention. Those callers need fallbacks or timeouts so they survive its failure.
Evidence E2, E3, E17, E20 (grounded)

**user-service** (document dependency): The design document does not mention that compose-post-service and nginx-thrift depend on user-service, yet it is called directly by 3 components and its failure takes down 4 components. Engineers cannot protect links they do not know about, so record these dependencies.
Evidence E10, E11, E18, E19 (grounded)

**compose-post-service** (reduce fan out): compose-post-service calls 7 other components directly, so a problem in any one of them can break posting. It fails along with every high-risk component above, including user-mongodb and post-storage-service. Fewer direct calls means fewer ways for posting to fail.
Evidence E14, E5, E7 (grounded)

**Summary.** The main risk is the user-data path: user-mongodb and user-memcached each take 7 components down with them in simulation, and the failure spreads through user-service and social-graph-service up to nginx-thrift. Several of these dependencies are missing from the design document, so the team may underestimate how far a single failure reaches.
