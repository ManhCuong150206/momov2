"""Đồ thị liên kết tài khoản (NetworkX) và gợi ý nhóm đồng bọn."""
import math
from datetime import datetime, timezone

import networkx as nx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.identity import User
from app.modules.risk import ml_models
from app.modules.wallet import Transaction


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def build_graph(db: Session) -> nx.Graph:
    g = nx.Graph()
    users = {u.id: u for u in db.execute(select(User).where(User.role == "user")).scalars()}
    for u in users.values():
        g.add_node(u.id)
    for sid, rid, n, total in db.execute(
        select(Transaction.sender_id, Transaction.receiver_id, func.count(), func.sum(Transaction.amount)).group_by(
            Transaction.sender_id, Transaction.receiver_id)
    ).all():
        if g.has_edge(sid, rid):
            g[sid][rid]["kinds"].append("transfer")
        else:
            g.add_edge(sid, rid, kinds=["transfer"], count=n, amount=int(total or 0))
    by_dev: dict[str, list[int]] = {}
    for u in users.values():
        if u.device_id:
            by_dev.setdefault(u.device_id, []).append(u.id)
    for dev, ids in by_dev.items():
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if g.has_edge(a, b):
                    g[a][b]["kinds"].append("device")
                else:
                    g.add_edge(a, b, kinds=["device"], device=dev)
    return g


def _features(db: Session, u: User, now: datetime) -> dict:
    txs = db.execute(select(Transaction).where(Transaction.sender_id == u.id)).scalars().all()
    n = len(txs)
    return {
        "account_age_days": float(min((now - _aware(u.created_at)).days, 1800)),
        "n_txn": float(n),
        "mean_amount_log": float(sum(math.log1p(t.amount) for t in txs) / n) if n else 0.0,
        "n_dest": float(len({t.receiver_id for t in txs})),
        "first_time_ratio": float(sum(1 for t in txs if t.is_first_time) / n) if n else 0.0,
        "mean_freq": float(n),
    }


def case_graph(db: Session, sender_id: int, victim_id: int) -> dict:
    now = datetime.now(timezone.utc)
    g = build_graph(db)
    comp = nx.node_connected_component(g, sender_id) if sender_id in g else {sender_id}
    comp = set(comp) | {victim_id}
    sub = g.subgraph(comp)
    sender = db.get(User, sender_id)
    nodes, group = [], []
    for uid in comp:
        u = db.get(User, uid)
        feat = _features(db, u, now)
        cluster, suspicious = (-1, False)
        if ml_models.models_available() and feat["n_txn"] > 0:
            cluster, suspicious = ml_models.cluster_of(feat)
        age = int(feat["account_age_days"])
        same_device = bool(sender.device_id) and u.device_id == sender.device_id and uid != sender_id
        sends_to_victim = sub.has_edge(uid, victim_id) and uid != victim_id
        is_group = uid != sender_id and uid != victim_id and (same_device or (suspicious and age < 30))
        nodes.append({
            "id": uid, "phone": u.phone, "name": u.name, "created_days_ago": age, "device_id": u.device_id,
            "flagged": u.flagged, "cluster": cluster, "suspicious_cluster": suspicious,
            "role": "victim" if uid == victim_id else ("sender" if uid == sender_id else "related"),
            "sends_to_victim": sends_to_victim,
        })
        if is_group:
            group.append(uid)
    edges = [{"source": a, "target": b, **{k: v for k, v in d.items()}} for a, b, d in sub.edges(data=True)]
    return {
        "nodes": nodes, "edges": edges, "suggested_group": group,
        "note": "Nhóm đồng bọn chỉ là gợi ý từ thành phần liên thông, thiết bị chung và cụm K-Means. Nhân viên cần xác minh.",
    }

