"""Real fault injection on the OpenTelemetry Astronomy Shop (run on your laptop).

Two experiments, both measured by the same 12 user journeys sent through the
shop's entry point (http://localhost:8080):

  1. Outage: stop one component's container, run the journeys, start it again.
     Done for every one of the 21 components in our graph.
  2. Feature-flag faults: switch on each of the shop's built-in failure flags
     (src/flagd/demo.flagd.json), run the journeys, switch it off again.

Needs: Docker Desktop running, Python 3.10+, the opentelemetry-demo folder.
Uses only the Python standard library.

Usage (from the project folder):
    python fault_injection/run_faults.py --repo ../opentelemetry-demo
Options: --only outage | flags   --components cart,flagd   --settle 20
Output : results/fault_injection.json   (send this file back for analysis)

The script leaves the shop running when it finishes. Stop it with
    docker compose -f compose.yaml -f compose.full.yaml down
in the opentelemetry-demo folder.
"""
import argparse
import json
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

BASE = "http://localhost:8080"
COMPOSE = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.full.yaml"]
COMPONENTS = ["accounting", "ad", "astronomy-db", "cart", "checkout", "currency", "email",
              "flagd", "flagd-ui", "fraud-detection", "frontend", "frontend-proxy",
              "image-provider", "kafka", "load-generator", "payment", "product-catalog",
              "quote", "recommendation", "shipping", "valkey-cart"]
FLAGS = {  # flag -> failing variant
    "adFailure": "on", "cartFailure": "100%", "paymentFailure": "100%",
    "paymentUnreachable": "on", "productCatalogFailure": "on",
    "recommendationCacheFailure": "on", "kafkaQueueProblems": "5sec",
    "kafkaConsumerDead": "on", "imageSlowLoad": "10sec",
}
PRODUCT = "OLJCESPC7Z"
PERSON = {"email": "larry_sergei@example.com",
          "address": {"streetAddress": "1600 Amphitheatre Parkway", "zipCode": "94043",
                      "city": "Mountain View", "state": "CA", "country": "United States"},
          "userCurrency": "USD",
          "creditCard": {"creditCardNumber": "4432-8015-6152-0454",
                         "creditCardExpirationMonth": 1, "creditCardExpirationYear": 2039,
                         "creditCardCvv": 672}}


def http(method, path, body=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:          # connection refused, timeout, reset
        return 0


def q(params):
    return "?" + urllib.parse.urlencode(params)


def journeys():
    """Run the 12 user journeys once. Returns {journey: passed}."""
    user = str(uuid.uuid4())
    item = {"productId": PRODUCT, "quantity": 1}
    ship = q({"itemList": json.dumps([item]), "currencyCode": "USD",
              "address": json.dumps(PERSON["address"])})
    ok = lambda s: 200 <= s < 300
    res = {
        "home_page": ok(http("GET", "/")),
        "list_products": ok(http("GET", "/api/products")),
        "product_detail": ok(http("GET", f"/api/products/{PRODUCT}")),
        "recommendations": ok(http("GET", "/api/recommendations" + q({"productIds": PRODUCT}))),
        "ads": ok(http("GET", "/api/data" + q({"contextKeys": "telescopes"}))),
        "currency_list": ok(http("GET", "/api/currency")),
        "add_to_cart": ok(http("POST", "/api/cart", {"item": item, "userId": user})),
        "view_cart": ok(http("GET", "/api/cart" + q({"sessionId": user, "currencyCode": "USD"}))),
        "shipping_quote": ok(http("GET", "/api/shipping" + ship)),
        "product_image": ok(http("GET", "/images/products/LensCleaningKit.jpg")),
        "flag_admin_ui": ok(http("GET", "/feature")),
    }
    res["checkout"] = ok(http("POST", "/api/checkout" + q({"currencyCode": "USD"}),
                              {**PERSON, "userId": user}, timeout=20))
    return res


def journeys_majority(repeats=3):
    runs = [journeys() for _ in range(repeats)]
    return {k: sum(r[k] for r in runs) * 2 > repeats for k in runs[0]}


def compose(*args, repo, check=True):
    return subprocess.run(COMPOSE + list(args), cwd=repo, capture_output=True, text=True,
                          check=check)


def states(repo):
    out = compose("ps", "-a", "--format", "json", repo=repo, check=False).stdout.strip()
    rows = []
    for line in out.splitlines():               # one JSON object per line (newer Compose)
        line = line.strip()
        if line.startswith("["):
            rows += json.loads(line)
        elif line:
            rows.append(json.loads(line))
    return {r["Service"]: r.get("State", "") for r in rows}


def wait_healthy(repo, limit=240):
    t0 = time.time()
    while time.time() - t0 < limit:
        st = states(repo)
        down = [c for c in COMPONENTS if st.get(c) != "running"]
        if down:
            compose("start", *down, repo=repo, check=False)
        elif all(journeys().values()):
            return round(time.time() - t0, 1)
        time.sleep(5)
    return None


def set_flag(repo, flag, variant):
    p = Path(repo) / "src" / "flagd" / "demo.flagd.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    old = d["flags"][flag]["defaultVariant"]
    d["flags"][flag]["defaultVariant"] = variant
    p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    return old


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="path to the opentelemetry-demo folder")
    ap.add_argument("--out", default="results/fault_injection.json")
    ap.add_argument("--only", choices=["outage", "flags"])
    ap.add_argument("--components", default=",".join(COMPONENTS))
    ap.add_argument("--settle", type=int, default=20, help="seconds to wait after each fault")
    a = ap.parse_args()
    repo = str(Path(a.repo).resolve())
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    print("Starting the shop (first time can take 10+ minutes to download images)...")
    compose("up", "-d", repo=repo)
    t = wait_healthy(repo, limit=900)
    if t is None:
        sys.exit("The shop did not become healthy. Check Docker Desktop has at least 8 GB RAM.")
    base = journeys_majority()
    print("Baseline journeys:", base)
    res = {"started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "machine": platform.platform(), "settle_seconds": a.settle,
           "docker": subprocess.run(["docker", "--version"], capture_output=True,
                                    text=True).stdout.strip(),
           "baseline": base, "outage": {}, "flags": {}}

    if a.only in (None, "outage"):
        for c in a.components.split(","):
            print(f"Outage: {c} ...", flush=True)
            compose("stop", c, repo=repo)
            time.sleep(a.settle)
            j = journeys_majority()
            st = states(repo)
            crashed = sorted(k for k in COMPONENTS if k != c and st.get(k) not in ("running", None))
            compose("start", c, repo=repo)
            rec = wait_healthy(repo)
            res["outage"][c] = {"journeys": j, "failed": sorted(k for k, v in j.items() if not v),
                                "other_containers_not_running": crashed,
                                "recovery_seconds": rec}
            print(f"   failed: {res['outage'][c]['failed']}")
            out.write_text(json.dumps(res, indent=2), encoding="utf-8")

    if a.only in (None, "flags"):
        for flag, variant in FLAGS.items():
            print(f"Flag: {flag}={variant} ...", flush=True)
            old = set_flag(repo, flag, variant)
            time.sleep(a.settle)
            j = journeys_majority()
            set_flag(repo, flag, old)
            time.sleep(10)
            res["flags"][flag] = {"variant": variant, "journeys": j,
                                  "failed": sorted(k for k, v in j.items() if not v)}
            print(f"   failed: {res['flags'][flag]['failed']}")
            out.write_text(json.dumps(res, indent=2), encoding="utf-8")

    res["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"\nSaved {out}. Next: python src/fault_analysis.py")


if __name__ == "__main__":
    main()
