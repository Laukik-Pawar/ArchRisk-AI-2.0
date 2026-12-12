"""The three risk models and their training loop.

  RandomForest  node features only, never sees the graph (non-graph baseline)
  GCN           2 x GCNConv, 64 hidden (slide 14). Sees 2 hops.
  GIN           ablation: GraphGPS without global attention (2 x GINConv)
  GraphGPS      2 x GPSConv(64, local GIN + 4-head global attention), random-walk
                structural encoding of 8 steps (slide 14). Every node can attend
                to every other node, so long failure chains are reachable.

All predict the hard-edge failure impact (0..1) of every node. Hyper-parameters
were fixed before the held-out results were seen and are the same for every
fold: Adam, lr 0.003, weight decay 5e-4, up to 300 epochs, early stopping on a
15 % validation split of the TRAINING graphs (patience 40).
"""
import copy

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.ensemble import RandomForestRegressor
from torch import nn
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, GINConv, GPSConv
from torch_geometric.utils import to_undirected

from risk_data import feature_matrix

HIDDEN, HEADS, RW_STEPS = 64, 4, 8


# ------------------------------------------------------------------ data
def random_walk_se(n, edge_index, steps=RW_STEPS):
    """Return probabilities of a random walk on the undirected graph,
    diag(P^k) for k = 1..steps (structure only, no labels)."""
    a = torch.zeros(n, n)
    if edge_index.numel():
        ei = to_undirected(edge_index, num_nodes=n)
        a[ei[0], ei[1]] = 1.0
    deg = a.sum(1, keepdim=True).clamp(min=1)
    p = a / deg
    out, pk = [], torch.eye(n)
    for _ in range(steps):
        pk = pk @ p
        out.append(torch.diagonal(pk))
    return torch.stack(out, 1)


def to_data(ag, emb):
    nodes = ag.nodes
    idx = {n: i for i, n in enumerate(nodes)}
    x = torch.tensor(feature_matrix(ag, emb))
    if ag.g.number_of_edges():
        ei = torch.tensor([[idx[u] for u, v in ag.g.edges()],
                           [idx[v] for u, v in ag.g.edges()]], dtype=torch.long)
    else:
        ei = torch.empty(2, 0, dtype=torch.long)
    lab = ag.label()
    y = torch.tensor([lab[n] for n in nodes], dtype=torch.float32)
    return Data(x=x, edge_index=ei, y=y, rwse=random_walk_se(len(nodes), ei),
                num_nodes=len(nodes))


# ------------------------------------------------------------------ models
class GCN(nn.Module):
    def __init__(self, d_in):
        super().__init__()
        self.c1, self.c2 = GCNConv(d_in, HIDDEN), GCNConv(HIDDEN, HIDDEN)
        self.out = nn.Linear(HIDDEN, 1)

    def embed(self, d):
        h = F.relu(self.c1(d.x, d.edge_index))
        h = F.dropout(h, 0.1, self.training)
        return F.relu(self.c2(h, d.edge_index))

    def forward(self, d):
        return torch.sigmoid(self.out(self.embed(d))).squeeze(-1)


class GIN(nn.Module):
    """Ablation: GraphGPS without the global attention (local GIN layers and the
    same random-walk encoding). Separates what attention adds from what the
    sum-aggregating GIN layer adds."""

    def __init__(self, d_in):
        super().__init__()
        self.inp = nn.Linear(d_in + RW_STEPS, HIDDEN)
        self.layers = nn.ModuleList(
            GINConv(nn.Sequential(nn.Linear(HIDDEN, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, HIDDEN)))
            for _ in range(2))
        self.norms = nn.ModuleList(nn.LayerNorm(HIDDEN) for _ in range(2))
        self.out = nn.Linear(HIDDEN, 1)

    def embed(self, d):
        h = self.inp(torch.cat([d.x, d.rwse], 1))
        for conv, norm in zip(self.layers, self.norms):
            h = norm(h + F.dropout(F.relu(conv(h, d.edge_index)), 0.1, self.training))
        return h

    def forward(self, d):
        return torch.sigmoid(self.out(self.embed(d))).squeeze(-1)


class RecordingMHA(nn.MultiheadAttention):
    """Multi-head attention that keeps its (head-averaged) attention weights."""
    last = None

    def forward(self, q, k, v, **kw):
        kw["need_weights"], kw["average_attn_weights"] = True, True
        out, w = super().forward(q, k, v, **kw)
        self.last = w.detach()
        return out, w


class GraphGPS(nn.Module):
    def __init__(self, d_in):
        super().__init__()
        self.inp = nn.Linear(d_in + RW_STEPS, HIDDEN)
        self.layers = nn.ModuleList()
        for _ in range(2):
            gin = GINConv(nn.Sequential(nn.Linear(HIDDEN, HIDDEN), nn.ReLU(),
                                        nn.Linear(HIDDEN, HIDDEN)))
            conv = GPSConv(HIDDEN, gin, heads=HEADS, dropout=0.1, norm="layer_norm")
            rec = RecordingMHA(HIDDEN, HEADS, dropout=0.1, batch_first=True)
            rec.load_state_dict(conv.attn.state_dict())
            conv.attn = rec
            self.layers.append(conv)
        self.out = nn.Linear(HIDDEN, 1)

    def embed(self, d):
        batch = getattr(d, "batch", None)
        if batch is None:
            batch = torch.zeros(d.num_nodes, dtype=torch.long)
        h = self.inp(torch.cat([d.x, d.rwse], 1))
        for conv in self.layers:
            h = conv(h, d.edge_index, batch=batch)
        return h

    def forward(self, d):
        return torch.sigmoid(self.out(self.embed(d))).squeeze(-1)

    @torch.no_grad()
    def attention_received(self, d):
        """Mean attention each node receives, averaged over queries, heads and
        both layers (for a single graph)."""
        self.eval()
        self.embed(d)
        ws = [conv.attn.last[0] for conv in self.layers]     # (N, N) each
        return torch.stack([w.mean(0) for w in ws]).mean(0).numpy()


# ------------------------------------------------------------------ training
def train_gnn(kind, train, seed, epochs=300, patience=40, weight_decay=5e-4):
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(train))
    n_val = max(1, int(0.15 * len(train)))
    val = [train[i] for i in order[:n_val]]
    tr = [train[i] for i in order[n_val:]]
    d_in = train[0].x.shape[1]
    model = {"gcn": GCN, "gin": GIN, "graphgps": GraphGPS}[kind](d_in)
    opt = torch.optim.Adam(model.parameters(), lr=0.003, weight_decay=weight_decay)
    loader = DataLoader(tr, batch_size=16, shuffle=True,
                        generator=torch.Generator().manual_seed(seed))
    best, best_state, wait = float("inf"), None, 0
    for _ in range(epochs):
        model.train()
        for b in loader:
            opt.zero_grad()
            loss = F.mse_loss(model(b), b.y)
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            v = float(np.mean([F.l1_loss(model(d), d.y).item() for d in val]))
        if v < best - 1e-5:
            best, best_state, wait = v, copy.deepcopy(model.state_dict()), 0
        else:
            wait += 1
            if wait >= patience:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model


@torch.no_grad()
def predict_gnn(model, d):
    model.eval()
    return model(d).numpy()


def train_rf(train, seed):
    x = np.vstack([d.x.numpy() for d in train])
    y = np.concatenate([d.y.numpy() for d in train])
    rf = RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=seed,
                               n_jobs=1)
    return rf.fit(x, y)
