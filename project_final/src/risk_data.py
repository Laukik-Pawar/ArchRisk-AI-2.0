"""Graphs, architecture variants, labels and node features for the risk models.

Label (slide 14): simulated failure impact using HARD edges only,
    impact(v) = |components that transitively depend on v| / (N - 1),
with the 13 code-verified soft edges of the Astronomy Shop removed
(data/soft_dependencies.json). The other systems have no verified soft edges,
so all their edges count as hard (stated as a limitation).

Model input graph: ALL edges (an extractor cannot tell hard from soft), edge
direction consumer -> provider, so in message passing a provider receives
messages from its consumers, i.e. from the components that would fail with it.

Node features (no graph metrics, see components.py):
    type one-hot (8) | stateful | log(1 + interfaces) / log(17) | text embedding
The text is "<name words> <type> <description>", with the names of all OTHER
components removed so a description like "queried by the product catalog"
cannot reveal who the neighbours are. The embedding is TF-IDF followed by
truncated SVD, fitted on the training systems only.

Variants: small graphs and few systems, so each true graph is perturbed into
architecture variants (assignment: "build several graphs ... variants"):
    * drop each edge with probability 0.15 (optional or undocumented calls)
    * add new edges that respect the layering
      load generator < gateway < frontend < service < config/queue/cache/datastore
    * with probability 0.5 add one or two new services, cloned from an
      existing service's attributes, with new consumers and providers
Labels are recomputed on every variant.
"""
import json
import math
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

import networkx as nx
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

import build_graph as bg
from components import TYPES, comp_type
import evaluate_extraction as ev

SYSTEMS = ["online_boutique", "astronomy_shop", "bank_of_anthos", "social_network",
           "hotel_reservation"]
NAMES = {"online_boutique": "Online Boutique", "astronomy_shop": "Astronomy Shop",
         "bank_of_anthos": "Bank of Anthos", "social_network": "Social Network",
         "hotel_reservation": "Hotel Reservation"}
LAYER = {"load_generator": 0, "gateway": 1, "frontend": 2, "service": 3,
         "config": 4, "queue": 4, "cache": 4, "datastore": 4}
TEXT_DIM = 8


@dataclass
class ArchGraph:
    system: str
    name: str                    # "truth", "variant-07", "extracted-run1"
    g: nx.DiGraph                # all edges (model input)
    soft: set = field(default_factory=set)
    attrs: dict = field(default_factory=dict)   # node -> catalogue entry

    @property
    def nodes(self):
        return sorted(self.g.nodes())

    def label(self):
        h = self.g.copy()
        h.remove_edges_from([e for e in self.soft if h.has_edge(*e)])
        n = h.number_of_nodes()
        return {v: len(nx.ancestors(h, v)) / (n - 1) for v in h}


def load_truth(key, root=Path(".")):
    gt = json.loads((root / "data" / "ground_truth" / f"{key}.json").read_text(encoding="utf-8"))
    comps = json.loads((root / "data" / "components" / f"{key}.json").read_text(encoding="utf-8"))
    g = nx.DiGraph()
    g.add_nodes_from(gt["nodes"])
    g.add_edges_from(tuple(e) for e in gt["edges"])
    soft = bg.load_soft_edges(key, root)
    return ArchGraph(key, "truth", g, soft, comps)


def load_extracted(key, run="run1", root=Path(".")):
    """The LLM-extracted graph, with features taken from the extraction itself
    (type, stateful, description) plus interface counts from the catalogue."""
    ext = json.loads((root / "extracted_blind" / run / f"{key}.json").read_text(encoding="utf-8"))
    comps = json.loads((root / "data" / "components" / f"{key}.json").read_text(encoding="utf-8"))
    c = lambda n: ev.canonical(key, n)
    g, attrs = nx.DiGraph(), {}
    for comp in ext["components"]:
        n = c(comp["id"])
        t = comp.get("type") if comp.get("type") in TYPES else comp_type(n)
        attrs[n] = {"type": t, "stateful": bool(comp.get("stateful")),
                    "interfaces": comps.get(n, {}).get("interfaces", 1),
                    "description": comp.get("description", "")}
        g.add_node(n)
    for d in ext["dependencies"]:
        u, v = c(d["source"]), c(d["target"])
        if u != v:
            g.add_edge(u, v)
            for x in (u, v):
                attrs.setdefault(x, {"type": comp_type(x), "stateful": False,
                                     "interfaces": 1, "description": ""})
    soft = {e for e in bg.load_soft_edges(key, root) if g.has_edge(*e)}
    return ArchGraph(key, f"extracted-{run}", g, soft, attrs)


def make_variant(base: ArchGraph, idx, rng: random.Random):
    g = base.g.copy()
    attrs = {n: dict(a) for n, a in base.attrs.items()}
    soft = set(base.soft)
    for e in list(g.edges()):
        if rng.random() < 0.15:
            g.remove_edge(*e)
    layer = {n: LAYER[attrs[n]["type"]] for n in g}

    def add_edges(k):
        nodes = list(g)
        for _ in range(k * 10):
            if k <= 0:
                break
            u, v = rng.choice(nodes), rng.choice(nodes)
            if u != v and layer[u] < 4 and layer[u] <= layer[v] and not g.has_edge(u, v) \
                    and attrs[v]["type"] != "load_generator":
                g.add_edge(u, v)
                k -= 1

    add_edges(max(1, round(0.1 * base.g.number_of_edges())))
    if rng.random() < 0.5:
        services = [n for n in g if attrs[n]["type"] == "service"]
        for j in range(rng.randint(1, 2)):
            if not services:
                break
            src = rng.choice(services)
            new = f"{src}-new{j + 1}"
            attrs[new] = dict(attrs[src])
            g.add_node(new)
            layer[new] = LAYER["service"]
            callers = [n for n in g if n != new and layer[n] in (1, 2, 3)]
            providers = [n for n in g if n != new and layer[n] >= 3]
            for u in rng.sample(callers, min(len(callers), rng.randint(1, 2))):
                g.add_edge(u, new)
            for v in rng.sample(providers, min(len(providers), rng.randint(1, 3))):
                g.add_edge(new, v)
    soft = {e for e in soft if g.has_edge(*e)}
    return ArchGraph(base.system, f"variant-{idx:02d}", g, soft, attrs)


def variants(base: ArchGraph, n, seed):
    rng = random.Random(f"{base.system}-{seed}")
    return [make_variant(base, i + 1, rng) for i in range(n)]


# ------------------------------------------------------------------ features
def _words(name):
    return " ".join(re.split(r"[-_]", name))


def node_text(ag: ArchGraph, n):
    a = ag.attrs[n]
    desc = a.get("description", "") or ""
    others = sorted((m for m in ag.attrs if m != n), key=len, reverse=True)
    for m in others:                     # hide neighbour names
        desc = re.sub(rf"\b{re.escape(m)}\b", " ", desc, flags=re.I)
        desc = re.sub(rf"\b{re.escape(_words(m))}\b", " ", desc, flags=re.I)
    return f"{_words(n.split('-new')[0])} {a['type'].replace('_', ' ')} {desc}".lower()


class TextEmbedder:
    def __init__(self, dim=TEXT_DIM, seed=0):
        self.tfidf = TfidfVectorizer(token_pattern=r"[a-z]{2,}", sublinear_tf=True)
        self.svd = TruncatedSVD(n_components=dim, random_state=seed)

    def fit(self, texts):
        self.svd.fit(self.tfidf.fit_transform(texts))
        return self

    def transform(self, texts):
        return self.svd.transform(self.tfidf.transform(texts))


def static_features(ag: ArchGraph, n):
    a = ag.attrs[n]
    onehot = [1.0 if a["type"] == t else 0.0 for t in TYPES]
    return onehot + [1.0 if a["stateful"] else 0.0,
                     math.log1p(a["interfaces"]) / math.log(17)]


def feature_matrix(ag: ArchGraph, emb: TextEmbedder):
    nodes = ag.nodes
    st = np.array([static_features(ag, n) for n in nodes], dtype=np.float32)
    tx = emb.transform([node_text(ag, n) for n in nodes]).astype(np.float32)
    return np.hstack([st, tx])


FEATURE_NAMES = [f"type={t}" for t in TYPES] + ["stateful", "interfaces"] + \
                [f"text_{i}" for i in range(TEXT_DIM)]
