"""Ground-truth graphs for the three systems added after the midterm.

The midterm parser (ground_truth.py) reads address variables from deployment
configs. For these three apps the configs alone are not enough, so each rule
below also checks the source code, the same way slide 13 checked soft edges.

Scope rule (same as the midterm): application services, datastores, queues,
config and service-discovery services count. Telemetry (jaeger) does not.
Edges point consumer -> provider.

  bank_of_anthos       (GoogleCloudPlatform/bank-of-anthos)
      Kubernetes manifests. A shared ConfigMap (service-api-config) gives every
      service that mounts it all five API addresses, so an edge u -> v needs
      (a) u's container receives an address variable whose host is v, AND
      (b) u's own source folder (code or README) names that variable.
  social_network       (delimitrou/DeathStarBench, socialNetwork/)
      Nodes = services in docker-compose.yml. C++ services: an edge for every
      config_json["<name>"] the service's own code reads. nginx-thrift: an edge
      for every Thrift client its Lua scripts create. media-frontend: the
      MongoDB its Lua scripts open.
  hotel_reservation    (delimitrou/DeathStarBench, hotelReservation/)
      Nodes = services in docker-compose.yml. gRPC calls from
      services/<s>/server.go (init...Client("srv-<t>")); datastores and consul
      from the config keys that cmd/<s>/main.go reads outside comments.

Usage: python src/ground_truth_more.py --repos ..
Writes data/ground_truth/<system>.json
"""
import argparse
import json
import re
from pathlib import Path

import yaml

TELEMETRY = {"jaeger", "jaeger-agent"}

SOURCES = {
    "bank_of_anthos": "GoogleCloudPlatform/bank-of-anthos @ db35fea",
    "social_network": "delimitrou/DeathStarBench @ 6ecb097 (socialNetwork/)",
    "hotel_reservation": "delimitrou/DeathStarBench @ 6ecb097 (hotelReservation/)",
}


def _host(value):
    """'postgresql://u:p@ledger-db:5432/db' -> 'ledger-db'; 'contacts:8080' -> 'contacts'."""
    v = str(value).split("//")[-1].split("@")[-1]
    return v.split("/")[0].split(":")[0]


# ------------------------------------------------------------ Bank of Anthos
BOA_SRC = {  # deployment name -> its source folder
    "frontend": "src/frontend", "loadgenerator": "src/loadgenerator",
    "userservice": "src/accounts/userservice", "contacts": "src/accounts/contacts",
    "accounts-db": "src/accounts/accounts-db", "ledgerwriter": "src/ledger/ledgerwriter",
    "balancereader": "src/ledger/balancereader",
    "transactionhistory": "src/ledger/transactionhistory", "ledger-db": "src/ledger/ledger-db",
}


def _folder_text(folder):
    out = []
    for p in Path(folder).rglob("*"):
        if p.is_file() and p.suffix in {".py", ".java", ".md", ".properties", ".yaml", ".yml", ".xml"}:
            try:
                out.append(p.read_text(errors="ignore", encoding="utf-8"))
            except OSError:
                pass
    return "\n".join(out)


def bank_of_anthos(repo):
    repo = Path(repo)
    docs = []
    for f in sorted((repo / "kubernetes-manifests").glob("*.yaml")):
        docs += [d for d in yaml.safe_load_all(f.read_text(encoding="utf-8")) if d]
    cmaps = {d["metadata"]["name"]: d.get("data", {}) for d in docs if d.get("kind") == "ConfigMap"}
    deps = [d for d in docs if d.get("kind") in ("Deployment", "StatefulSet")]
    nodes = sorted(d["metadata"]["name"] for d in deps)
    edges, evidence = set(), []
    for d in deps:
        u = d["metadata"]["name"]
        code = _folder_text(repo / BOA_SRC[u])
        for c in d["spec"]["template"]["spec"]["containers"]:
            env = {e["name"]: e.get("value") for e in c.get("env", []) if "value" in e}
            for ref in c.get("envFrom", []):
                env.update(cmaps.get(ref.get("configMapRef", {}).get("name"), {}))
            for var, val in env.items():
                if val is None or not re.search(r"(ADDR|URI|URL)$", var):
                    continue
                v = _host(val)
                if v in nodes and v != u and var in code:
                    edges.add((u, v))
                    evidence.append([u, v, f"{var}={val}"])
    return {"nodes": nodes, "edges": sorted(map(list, edges)), "evidence": sorted(evidence)}


# ------------------------------------------------------------ Social Network
def _camel_to_kebab(name):  # ComposePostService -> compose-post-service
    return re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()


def social_network(repo):
    root = Path(repo) / "socialNetwork"
    comp = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    nodes = sorted(n for n in comp if n not in TELEMETRY)
    edges, evidence = set(), []
    for d in sorted((root / "src").iterdir()):
        if not d.is_dir() or not d.name.endswith("Service"):
            continue
        u = _camel_to_kebab(d.name)
        if u not in nodes:          # e.g. WriteHomeTimelineService is not deployed
            continue
        text = "\n".join(p.read_text(errors="ignore", encoding="utf-8") for p in d.glob("*.[ch]pp")) + \
               "\n".join(p.read_text(errors="ignore", encoding="utf-8") for p in d.glob("*.h"))
        for v in sorted(set(re.findall(r'config_json\["([a-z0-9-]+)"\]', text))):
            if v in nodes and v != u:
                edges.add((u, v))
                evidence.append([u, v, f'src/{d.name}: config_json["{v}"]'])
    lua = "\n".join(p.read_text(errors="ignore", encoding="utf-8")
                    for p in (root / "nginx-web-server" / "lua-scripts").rglob("*.lua"))
    for cls in sorted(set(re.findall(r"([A-Za-z]+Service)Client", lua))):
        v = _camel_to_kebab(cls)
        if v in nodes:
            edges.add(("nginx-thrift", v))
            evidence.append(["nginx-thrift", v, f"nginx-web-server/lua-scripts: {cls}Client"])
    mlua = "\n".join(p.read_text(errors="ignore", encoding="utf-8")
                     for p in (root / "media-frontend" / "lua-scripts").rglob("*.lua"))
    for v in nodes:
        if v != "media-frontend" and re.search(rf'"{re.escape(v)}"', mlua):
            edges.add(("media-frontend", v))
            evidence.append(["media-frontend", v, f'media-frontend/lua-scripts: "{v}"'])
    return {"nodes": nodes, "edges": sorted(map(list, edges)), "evidence": sorted(evidence)}


# ------------------------------------------------------------ Hotel Reservation
def hotel_reservation(repo):
    root = Path(repo) / "hotelReservation"
    comp = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    nodes = sorted(n for n in comp if n not in TELEMETRY)
    cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
    edges, evidence = set(), []
    for d in sorted((root / "services").iterdir()):
        u = d.name
        if u not in nodes:
            continue
        server = (d / "server.go").read_text(encoding="utf-8")
        for t in re.findall(r'init[A-Za-z]*\("srv-([a-z]+)"\)', server):
            if t in nodes and t != u:
                edges.add((u, t))
                evidence.append([u, t, f'services/{u}/server.go: "srv-{t}"'])
        main = root / "cmd" / u / "main.go"
        live = "\n".join(l for l in main.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("//"))
        for key in sorted(set(re.findall(r'result\["([A-Za-z]+)"\]', live))):
            if key in cfg and ("Address" in key):
                v = _host(cfg[key])
                if v in nodes and v != u:
                    edges.add((u, v))
                    evidence.append([u, v, f'cmd/{u}/main.go: {key}={cfg[key]}'])
    return {"nodes": nodes, "edges": sorted(map(list, edges)), "evidence": sorted(evidence)}


NAMES = {
    "bank_of_anthos": "Bank of Anthos",
    "social_network": "DeathStarBench Social Network",
    "hotel_reservation": "DeathStarBench Hotel Reservation",
}

PARSERS = {
    "bank_of_anthos": lambda r: bank_of_anthos(Path(r) / "bank-of-anthos"),
    "social_network": lambda r: social_network(Path(r) / "DeathStarBench"),
    "hotel_reservation": lambda r: hotel_reservation(Path(r) / "DeathStarBench"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default="..")
    ap.add_argument("--out", default="data/ground_truth")
    a = ap.parse_args()
    for key, fn in PARSERS.items():
        gt = fn(a.repos)
        gt = {"system": NAMES[key], **gt, "source": SOURCES[key]}
        Path(a.out, f"{key}.json").write_text(json.dumps(gt, indent=2) + "\n", encoding="utf-8")
        print(f"{key}: {len(gt['nodes'])} nodes, {len(gt['edges'])} edges")


if __name__ == "__main__":
    main()
