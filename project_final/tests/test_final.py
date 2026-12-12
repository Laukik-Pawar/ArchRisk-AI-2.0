"""Tests for the components added for the final project.

Small inputs whose answers can be checked by hand, plus consistency checks
that recompute the reported numbers from the saved raw results.
"""
import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import advice as adv                     # noqa: E402
import components as cp                  # noqa: E402
import experiment as exm                 # noqa: E402
import fault_analysis as fa              # noqa: E402
import ground_truth_more as gtm          # noqa: E402
import risk_data as rd                   # noqa: E402
import risk_models as rm                 # noqa: E402

REPOS = ROOT.parent
needs_new_repos = pytest.mark.skipif(
    not (REPOS / "bank-of-anthos").exists() or not (REPOS / "DeathStarBench").exists(),
    reason="bank-of-anthos / DeathStarBench not cloned next to the project")


@pytest.fixture(autouse=True)
def _cwd(monkeypatch):
    monkeypatch.chdir(ROOT)


# ---------------------------------------------------------------- ground truth
@pytest.mark.parametrize("value,host", [
    ("ledgerwriter:8080", "ledgerwriter"),
    ("jdbc:postgresql://ledger-db:5432/postgresdb", "ledger-db"),
    ("postgresql://u:p@accounts-db:5432/accounts-db", "accounts-db"),
    ("mongodb-geo:27017", "mongodb-geo"),
])
def test_host_parsing(value, host):
    assert gtm._host(value) == host


def test_camel_to_kebab():
    assert gtm._camel_to_kebab("ComposePostService") == "compose-post-service"


def test_saved_ground_truth_counts():
    counts = {k: json.loads((ROOT / f"data/ground_truth/{k}.json").read_text(encoding="utf-8"))
              for k in ("bank_of_anthos", "social_network", "hotel_reservation")}
    assert [(len(g["nodes"]), len(g["edges"])) for g in counts.values()] == [(9, 12), (26, 33), (23, 31)]
    assert "jaeger" not in counts["hotel_reservation"]["nodes"]      # telemetry excluded


@needs_new_repos
def test_ground_truth_rebuilds_from_repos():
    boa = gtm.bank_of_anthos(REPOS / "bank-of-anthos")
    assert ["ledgerwriter", "balancereader"] in boa["edges"]
    # frontend receives all five API addresses AND uses them; ledgerwriter
    # receives all five but its code only uses BALANCES_API_ADDR
    assert sum(e[0] == "ledgerwriter" for e in boa["edges"]) == 2
    sn = gtm.social_network(REPOS / "DeathStarBench")
    assert ["nginx-thrift", "compose-post-service"] in sn["edges"]
    assert "write-home-timeline-service" not in sn["nodes"]          # not deployed
    hr = gtm.hotel_reservation(REPOS / "DeathStarBench")
    assert ["search", "geo"] in hr["edges"]
    assert ["attractions", "memcached-attractions"] not in hr["edges"]   # commented out in code


# ---------------------------------------------------------------- components
@pytest.mark.parametrize("name,t", [("valkey-cart", "cache"), ("astronomy-db", "datastore"),
                                    ("mongodb-geo", "datastore"), ("kafka", "queue"),
                                    ("flagd", "config"), ("flagd-ui", "frontend"),
                                    ("frontend-proxy", "gateway"), ("load-generator", "load_generator"),
                                    ("checkout", "service")])
def test_type_rules(name, t):
    assert cp.comp_type(name) == t


def test_proto_operation_count():
    text = "service CartService {\n  rpc AddItem(A) returns (B) {}\n  rpc GetCart(A) returns (B) {}\n}\n"
    assert cp.proto_ops(text) == {"cartservice": 2}
    assert cp.match_ops("cart", cp.proto_ops(text)) == 2


# ---------------------------------------------------------------- labels, features
def toy():
    g = nx.DiGraph([("fe", "svc"), ("svc", "db"), ("fe", "flags"), ("svc", "flags")])
    attrs = {n: {"type": t, "stateful": t == "datastore", "interfaces": 1,
                 "description": d}
             for n, t, d in [("fe", "frontend", "web ui that calls svc"),
                             ("svc", "service", "business logic"),
                             ("db", "datastore", "database used by svc"),
                             ("flags", "config", "feature flags")]}
    return rd.ArchGraph("toy", "truth", g, {("svc", "flags")}, attrs)


def test_label_hand_example():
    lab = toy().label()
    # db: svc and fe depend on it -> 2 of 3 others. flags: only fe (svc->flags is soft) -> 1/3.
    assert lab["db"] == pytest.approx(2 / 3)
    assert lab["flags"] == pytest.approx(1 / 3)
    assert lab["fe"] == 0


def test_features_do_not_depend_on_edges():
    """No-leakage check: changing the edges must not change any input feature."""
    a = toy()
    b = rd.ArchGraph("toy", "truth", nx.DiGraph(), set(), a.attrs)
    b.g.add_nodes_from(a.g.nodes)
    emb = rd.TextEmbedder(dim=2).fit([rd.node_text(a, n) for n in a.nodes])
    assert np.allclose(rd.feature_matrix(a, emb), rd.feature_matrix(b, emb))


def test_node_text_hides_neighbour_names():
    t = rd.node_text(toy(), "db")
    assert "svc" not in t and "database" in t


def test_variants_respect_layering_and_keep_labels_in_range():
    base = rd.load_truth("astronomy_shop")
    for v in rd.variants(base, 5, seed=0):
        lab = v.label()
        assert all(0 <= x <= 1 for x in lab.values())
        for u, w in set(v.g.edges()) - set(base.g.edges()):
            assert rd.LAYER[v.attrs[u]["type"]] <= rd.LAYER[v.attrs[w]["type"]]
        assert v.soft <= set(v.g.edges())


def test_random_walk_encoding_on_a_path():
    ei = rm.torch.tensor([[0], [1]])
    se = rm.random_walk_se(2, ei, steps=2)
    # two nodes joined by one edge: you can never return in 1 step, always in 2
    assert se[:, 0].tolist() == [0, 0] and se[:, 1].tolist() == [1, 1]


@pytest.mark.parametrize("kind", ["gcn", "gin", "graphgps"])
def test_models_output_probabilities(kind):
    a = toy()
    emb = rd.TextEmbedder(dim=2).fit([rd.node_text(a, n) for n in a.nodes])
    d = rm.to_data(a, emb)
    model = {"gcn": rm.GCN, "gin": rm.GIN, "graphgps": rm.GraphGPS}[kind](d.x.shape[1])
    out = rm.predict_gnn(model, d)
    assert out.shape == (4,) and ((out >= 0) & (out <= 1)).all()


# ---------------------------------------------------------------- metrics, tiers
def test_metrics_hand_example():
    m = exm.metrics([0.1, 0.2, 0.3], [0.0, 0.2, 0.4])
    assert m["mae"] == pytest.approx(0.2 / 3)
    assert m["spearman"] == pytest.approx(1.0) and m["kendall"] == pytest.approx(1.0)


def test_tiers_are_ordered_by_value():
    t = exm.tiers_from([0.0, 0.01, 0.5, 0.52, 0.9, 0.95])
    assert list(t) == [0, 0, 1, 1, 2, 2]


def test_reported_summary_matches_raw_rows():
    """Every headline number is recomputed from metrics_per_graph.csv."""
    m = pd.read_csv(ROOT / "results/final/metrics_per_graph.csv")
    s = json.loads((ROOT / "results/final/summary.json").read_text(encoding="utf-8"))
    per_seed = m.groupby(["seed", "method"]).spearman.mean().unstack()
    for meth in per_seed.columns:
        assert s["overall_mean_over_systems"][meth]["spearman"]["mean"] == \
            pytest.approx(per_seed[meth].mean(), abs=6e-4)
    assert m.seed.nunique() == 5 and m.held_out.nunique() == 5
    assert (m.groupby(["seed", "held_out", "method"]).size() == 31).all()


# ---------------------------------------------------------------- advice check
def test_grounding_check_catches_invented_numbers():
    ev = {"facts": [{"key": "E1", "text": "db fails: 6 components fail with it.", "components": ["db"]}]}
    good = {"recommendations": [{"component": "db", "action": "add_redundancy",
                                 "why": "6 components fail with it.", "evidence": ["E1"]}],
            "summary": "db is the main risk."}
    bad = {"recommendations": [{"component": "db", "action": "add_redundancy",
                                "why": "60 components fail with it.", "evidence": ["E1"]},
                               {"component": "cache", "action": "buy_more_servers",
                                "why": "x", "evidence": []}],
           "summary": ""}
    assert all(r["grounded"] for r in adv.check(good, ev))
    rows = adv.check(bad, ev)
    assert not rows[0]["grounded"] and "number 60" in rows[0]["problems"][0]
    assert len(rows[1]["problems"]) == 3


def test_saved_advice_is_fully_grounded():
    for f in (ROOT / "results/final").glob("advice_check_*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert d["grounded"] == d["items"], f.name


# ---------------------------------------------------------------- fault analysis
def test_fault_analysis_on_synthetic_results():
    truth = rd.load_truth("astronomy_shop")
    journeys = [f"j{i}" for i in range(12)]
    lab = truth.label()
    # fake outage results where observed impact equals the hard-edge label
    outage = {c: {"failed": journeys[:round(12 * lab[c])]} for c in truth.nodes}
    fi = {"baseline": {j: True for j in journeys}, "outage": outage, "flags": {}}
    preds = pd.DataFrame({"pred_graphgps": lab}).rename_axis("component")
    out = fa.analyse(fi, preds)
    assert out["agreement_with_observed"]["label_hard_only"]["spearman"] > 0.95
    assert out["soft_edge_checks"]["flagd"]["soft_claim_holds"]


# ---------------------------------------------------------------- Gemini runner (added systems)
def test_gemini_more_sends_image_and_saves_valid_json(tmp_path, monkeypatch):
    import gemini_runs_more as gr
    sent = []

    def fake(client, model, prompt, image=None):
        sent.append((model, image, "DOCUMENT" not in prompt.split("DOCUMENT:")[-1][:10]))
        return (ROOT / "extracted_blind/run1/social_network.json").read_text(encoding="utf-8")

    monkeypatch.setattr(gr, "call_gemini", fake)
    gr.extract(None, "gemini-x", "social_network", tmp_path)
    saved = json.loads((tmp_path / "social_network.json").read_text(encoding="utf-8"))
    assert sent[0][1] == "data/docs/social_network_arch.png"
    assert saved["llm"] == "gemini-x" and saved["image"].endswith(".png")
    import extractor
    assert extractor.validate(saved) == []


# ---------------------------------------------------------------- prediction path
def test_predict_builds_graph_and_report_from_any_extraction():
    import predict as pr
    ext = {"components": [{"id": "Web UI", "type": "frontend", "stateful": False, "description": "pages"},
                          {"id": "orders", "type": "service", "stateful": False, "description": "orders"},
                          {"id": "orders db", "type": "datastore", "stateful": True, "description": "rows"}],
           "dependencies": [{"source": "Web UI", "target": "orders"},
                            {"source": "orders", "target": "orders db"}]}
    ag = pr.graph_from_extraction(ext, "toy")
    assert sorted(ag.g.edges()) == [("orders", "orders-db"), ("web-ui", "orders")]
    emb = rd.TextEmbedder(dim=2).fit([rd.node_text(ag, n) for n in ag.nodes])
    model = rm.GraphGPS(len(rd.static_features(ag, "orders")) + 2)
    df = pr.predict(ag, model, emb)
    assert list(df["rank"]) == [1, 2, 3] and set(df.risk_tier) <= {"high", "medium", "low"}
    assert dict(zip(df.component, df.simulated_impact_on_extracted_graph))["orders-db"] == 1.0
