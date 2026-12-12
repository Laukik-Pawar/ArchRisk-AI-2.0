# Design advice: Online Boutique

Drafted by: a fresh Claude Opus 5.5 instance given only prompts/advice_prompt.md and the evidence file (Dec 10, 2026). Checked by `src/advice.py check` against `results/final/evidence_online_boutique.json`: 5 of 5 items grounded.

**redis-cart** (add redundancy): In simulation, a redis-cart failure takes down 36% of the other components (the model predicts 33%, high risk tier). cartservice, checkoutservice, frontend and loadgenerator all fail with it. This one cache is a single point of failure, so a standby copy would stop that chain reaction.
Evidence E2, E3 (grounded)

**productcatalogservice** (add redundancy): In simulation, a productcatalogservice failure takes down 36% of the other components (the model predicts 29%, high risk tier), including checkoutservice, frontend, loadgenerator and recommendationservice. It is called directly by 3 components, so a second instance protects several paths at once.
Evidence E4, E5, E16 (grounded)

**checkoutservice** (add fallback or timeout): checkoutservice calls 6 components directly and fails whenever cartservice, currencyservice, shippingservice or paymentservice fails. Timeouts and fallback behaviour on these calls would keep one slow or broken provider from taking checkout down with it.
Evidence E14, E7, E9, E11, E13 (grounded)

**currencyservice** (document dependency): currencyservice is high risk: in simulation its failure takes down 27% of the other components (the model predicts 24%). Yet the design document does not say that checkoutservice depends on it, so readers would underestimate its impact. Add this dependency to the document.
Evidence E8, E9, E17 (grounded)

**paymentservice** (monitor closely): The model rates paymentservice medium risk at 14%, but in simulation its failure takes down 27% of the other components, including checkoutservice, frontend and loadgenerator. The model underestimates this service, so watch it closely instead of trusting the medium tier.
Evidence E12, E13 (grounded)

**Summary.** The main risk sits in shared backends, especially redis-cart and productcatalogservice, whose failures spread through checkoutservice and frontend to a large share of the system. Because checkoutservice and frontend each depend directly on many providers, and some of those links are missing from the design document, one backend fault can break the main shopping path.
