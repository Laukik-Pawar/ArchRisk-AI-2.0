"""Component catalogue: the node attributes the risk models may use.

The assignment's no-leakage rule: the label is computed from the graph, so
the model must not get graph metrics (degree, betweenness, ...) as inputs.
Every attribute here is about the component itself, never about who it is
connected to:

  type        gateway / frontend / service / datastore / cache / queue / config /
              load_generator, from the deployment name (rules below)
  stateful    true for datastores, caches, queues and consul
  interfaces  number of operations in the component's own API definition
              (gRPC .proto, Thrift .thrift, REST endpoint table, Next.js API
              routes). Components without an API definition (databases,
              caches, queues, config servers, web UIs) get 1, load generators 0.
  description the one-sentence description the LLM wrote in blind run 1, when
              the LLM found the component; otherwise a neutral template
              "<name words> (<type>)". Hotel Reservation has no design document,
              so all its descriptions are templates.

Usage : python src/components.py --repos ..
Writes: data/components/<system>.json
"""
import argparse
import json
import re
from pathlib import Path

import evaluate_extraction as ev

SYSTEMS = ["online_boutique", "astronomy_shop", "bank_of_anthos", "social_network",
           "hotel_reservation"]
TYPES = ["gateway", "frontend", "service", "datastore", "cache", "queue", "config",
         "load_generator"]

RULES = [  # first match wins
    ("load_generator", r"load"),
    ("queue", r"kafka|rabbitmq"),
    ("config", r"^flagd$|consul"),
    ("cache", r"redis|valkey|memcached"),
    ("datastore", r"-db$|^db-|mongodb|postgres|mysql"),
    ("gateway", r"proxy|nginx"),
    ("frontend", r"frontend|-ui$"),
]


def comp_type(name):
    for t, pat in RULES:
        if re.search(pat, name):
            return t
    return "service"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def proto_ops(text):
    """{normalised service name: number of rpc} from proto/thrift text."""
    out = {}
    for m in re.finditer(r"service\s+(\w+)\s*\{(.*?)\n\}", text, re.S):
        body = m.group(2)
        n = len(re.findall(r"^\s*rpc\s+\w+", body, re.M)) or \
            len(re.findall(r"^\s*[\w<>,\s]+?\s+\w+\s*\(", body, re.M))
        out[norm(m.group(1))] = n
    return out


def match_ops(node, ops):
    k = norm(node)
    for cand in (k, k + "service", k.replace("service", "") + "service"):
        if cand in ops:
            return ops[cand]
    return None


def interface_counts(key, repos, nodes):
    r = Path(repos)
    ops = {}
    if key == "online_boutique":
        ops = proto_ops((r / "microservices-demo/protos/demo.proto").read_text(encoding="utf-8"))
    elif key == "astronomy_shop":
        ops = proto_ops((r / "opentelemetry-demo/pb/demo.proto").read_text(encoding="utf-8"))
        api = r / "opentelemetry-demo/src/frontend/pages/api"
        if api.exists():
            ops["frontend"] = sum(1 for p in api.rglob("*.ts"))
    elif key == "social_network":
        ops = proto_ops((r / "DeathStarBench/socialNetwork/social_network.thrift").read_text(encoding="utf-8"))
    elif key == "hotel_reservation":
        for p in (r / "DeathStarBench/hotelReservation/services").glob("*/proto/*.proto"):
            ops[norm(p.parent.parent.name)] = len(re.findall(r"^\s*rpc\s+\w+", p.read_text(encoding="utf-8"), re.M))
    elif key == "bank_of_anthos":
        from ground_truth_more import BOA_SRC
        for n, folder in BOA_SRC.items():
            rd = r / "bank-of-anthos" / folder / "README.md"
            if rd.exists():
                rows = re.findall(r"^\|\s*`?/[^|]*\|", rd.read_text(encoding="utf-8"), re.M)
                if rows:
                    ops[norm(n)] = len(rows)
    out = {}
    for n in nodes:
        c = match_ops(n, ops)
        t = comp_type(n)
        out[n] = c if c is not None else (0 if t == "load_generator" else 1)
    return out


def llm_descriptions(key, root=Path(".")):
    p = root / "extracted_blind" / "run1" / f"{key}.json"
    if not p.exists():
        return {}
    ext = json.loads(p.read_text(encoding="utf-8"))
    return {ev.canonical(key, c["id"]): c.get("description", "") for c in ext["components"]}


def build(key, repos, root=Path(".")):
    gt = json.loads((root / "data" / "ground_truth" / f"{key}.json").read_text(encoding="utf-8"))
    iface = interface_counts(key, repos, gt["nodes"])
    desc = llm_descriptions(key, root)
    comps = {}
    for n in gt["nodes"]:
        t = comp_type(n)
        d = desc.get(n)
        comps[n] = {
            "type": t,
            "stateful": t in ("datastore", "cache", "queue") or n == "consul",
            "interfaces": iface[n],
            "description": d if d else f"{n.replace('-', ' ')} ({t.replace('_', ' ')})",
            "description_source": "llm_blind_run1" if d else "template",
        }
    return comps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default="..")
    a = ap.parse_args()
    Path("data/components").mkdir(parents=True, exist_ok=True)
    for key in SYSTEMS:
        comps = build(key, a.repos)
        Path(f"data/components/{key}.json").write_text(json.dumps(comps, indent=2) + "\n", encoding="utf-8")
        llm = sum(c["description_source"] == "llm_blind_run1" for c in comps.values())
        print(f"{key}: {len(comps)} components, {llm} LLM descriptions")


if __name__ == "__main__":
    main()
