"""Sổ cái khép kín cho một lượt trình diễn. Mỗi chủ ví có một phiên độc lập."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Integer, JSON, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.identity import User, require_role
from app.modules.notifications import push
from app.shared.db import Base, get_db

router = APIRouter(prefix="/dye")
owner = require_role("user")
PEERS = "BCDEFG"


class Run(Base):
    __tablename__ = "demo_dye_runs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    state: Mapped[dict] = mapped_column(JSON)


class Command(BaseModel):
    action: Literal["start", "split", "move", "exit", "release", "recover", "reset", "report", "verify"]
    version: int = Field(ge=0)
    amount: int = Field(default=3_000_000, strict=True, ge=1, le=5_000_000)
    source: Literal["B", "C", "D", "E", "F", "G"] = "B"
    target: Literal["B", "C", "D", "E", "F", "G"] = "C"
    gateway: Literal["ATM", "Crypto P2P", "Ngân hàng ngoài ví", "Cửa hàng"] = "ATM"
    unknown_call: bool = True
    sharing: bool = True
    new_receiver: bool = False
    shared_device: bool = False
    pasted: bool = False
    accessibility: bool = False
    guardian: bool = True
    note: str = Field(default="Phí hồ sơ", max_length=100)


def initial():
    return {"phase": "ready", "balance": 5_000_000, "escrow": 0, "score": None, "signals": [],
            "taint_id": None, "expires": None, "guardian_alert": False, "locked": [],
            "wallets": {k: {"clean": 1_000_000 if k == "B" else 0, "shadow": 0} for k in PEERS},
            "edges": [], "events": []}


def assess(c, balance):
    factors = [(c.unknown_call, 35, "Cuộc gọi lạ"), (c.sharing or c.accessibility, 30, "Chia sẻ màn hình hoặc bật trợ năng"),
               (c.new_receiver, 15, "Ví nhận mở dưới 14 ngày"), (c.shared_device, 20, "Ít nhất 3 ví chung thiết bị"),
               (c.pasted and c.amount * 10 > balance * 7, 20, "Dán số tài khoản và chuyển hơn 70% số dư")]
    terms = [(label, weight) for active, weight, label in factors if active]
    return min(100, sum(w for _, w in terms)), terms


def move(s, source, target, amount):
    if source == target:
        raise HTTPException(400, "Hãy chọn hai ví khác nhau.")
    wallet = s["wallets"][source]
    total = wallet["clean"] + wallet["shadow"]
    if not 0 < amount <= total:
        raise HTTPException(400, "Số dư mô phỏng không đủ.")
    marked = (amount * wallet["shadow"] + total // 2) // total
    for key, value in (("clean", amount - marked), ("shadow", marked)):
        wallet[key] -= value
        s["wallets"][target][key] += value
    s["edges"].append({"from": source, "to": target, "amount": amount, "marked": marked,
                       "taint_id": s["taint_id"] if marked else None})


def finish(s, recover, exit_source=None):
    amount = s["escrow"]
    marked_edges = [e for e in s["edges"] if e["marked"] and e.get("taint_id", s["taint_id"]) == s["taint_id"]]
    graph = nx.DiGraph((e["from"], e["to"]) for e in marked_edges)
    for wallet in s["wallets"].values():
        if not recover:
            wallet["clean"] += wallet["shadow"]
        wallet["shadow"] = 0
    if recover:
        s["balance"] += s["escrow"]
        # One origin and one lot per simulation. Include siblings even after they forwarded the lot.
        s["locked"] = sorted(nx.descendants(graph, "A"))
    s["settlement"] = {"amount": amount, "exit_source": exit_source, "taint_id": s["taint_id"],
                       "edges": marked_edges if recover else [], "frozen": list(s["locked"])}
    s["phase"] = "recovered" if recover else "released"
    s["escrow"] = 0
    s["events"].append("Đã hoàn khoản giữ tại nguồn cho A." if recover else "Đã xác minh giao dịch hợp lệ và thanh toán cho các ví đang giữ tiền.")


def review(s, reported):
    s["phase"] = "review"
    s["events"].append("Người gửi báo bị ép chuyển. Đã dừng luân chuyển để xác minh." if reported
                       else "Đã hết thời gian theo dấu. Quỹ tiếp tục được giữ để xác minh.")


def apply(s, c, now):
    if c.action == "reset":
        return initial()
    if c.action == "start" and s["phase"] == "ready":
        if c.amount > s["balance"]:
            raise HTTPException(400, "Số dư mô phỏng không đủ.")
        score, signals = assess(c, s["balance"])
        s.update(score=score, signals=signals)
        if score > 85:
            s.update(phase="blocked")
            s["events"].append("Đã chặn lệnh trước khi trừ tiền. Ví nhận vẫn có thể được xác minh.")
            return s
        gray = score >= 50
        s["balance"] -= c.amount
        s["wallets"]["B"]["shadow" if gray else "clean"] += c.amount
        s["edges"].append({"from": "A", "to": "B", "amount": c.amount, "marked": c.amount if gray else 0})
        s["phase"] = "active" if gray else "paid"
        if gray:
            s.update(taint_id=uuid4().hex, escrow=c.amount, guardian_alert=c.guardian,
                     expires=(now + timedelta(hours=24)).isoformat())
        s["edges"][-1]["taint_id"] = s["taint_id"]
        s["transfer_note"] = c.note
        s["events"].append("Đã ghi có nội bộ cho B.")
        return s
    if s["phase"] == "review" and c.action in ("verify", "recover"):
        finish(s, c.action == "recover")
        return s
    if s["phase"] != "active":
        raise HTTPException(409, "Phiên không ở trạng thái luân chuyển token.")
    if c.action in ("split", "move") and len(s["edges"]) > 195:
        raise HTTPException(400, "Đã đạt giới hạn bước cho một phiên trình diễn.")
    if c.action == "split":
        total = sum(s["wallets"]["B"].values())
        if total < 5:
            raise HTTPException(400, "Ví B không đủ để chia năm nhánh.")
        each, extra = divmod(total, 5)
        for i, peer in enumerate(PEERS[1:]):
            move(s, "B", peer, each + int(i < extra))
    elif c.action == "move":
        move(s, c.source, c.target, c.amount)
    elif c.action == "exit":
        wallet = s["wallets"][c.source]
        if sum(wallet.values()) < c.amount:
            raise HTTPException(400, "Số dư mô phỏng không đủ.")
        if wallet["shadow"]:
            s["events"].append(f"{c.source} → {c.gateway}: từ chối thanh toán trước khi ghi có.")
            finish(s, True, c.source)
        else:
            wallet["clean"] -= c.amount
            s["events"].append(f"{c.source} → {c.gateway}: đã chi {c.amount}đ tiền sạch.")
    elif c.action in ("report", "release"):
        review(s, c.action == "report")
    elif c.action == "recover":
        finish(s, True)
    else:
        raise HTTPException(409, "Thao tác không phù hợp với trạng thái phiên.")
    return s


def save(db, user_id, version, state):
    if version == 0:
        stmt = insert(Run).values(user_id=user_id, version=1, state=state).on_conflict_do_nothing()
    else:
        stmt = update(Run).where(Run.user_id == user_id, Run.version == version).values(version=version + 1, state=state)
    if db.execute(stmt).rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Phiên đã thay đổi. Hãy tải lại.")
    db.commit()
    push(user_id, "dye_changed", {"version": version + 1, "phase": state["phase"]})
    return {**state, "version": version + 1}


def current(db, user_id, now):
    row = db.get(Run, user_id)
    if row is None:
        return {**initial(), "version": 0}
    state = row.state.copy()
    if state["phase"] == "active" and now >= datetime.fromisoformat(state["expires"]):
        review(state, False)
        return save(db, user_id, row.version, state)
    return {**state, "version": row.version}


@router.get("")
def read(user: User = Depends(owner), db: Session = Depends(get_db)):
    return current(db, user.id, datetime.now(timezone.utc))


@router.post("")
def act(c: Command, user: User = Depends(owner), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    s = current(db, user.id, now)
    if s.pop("version") != c.version:
        raise HTTPException(409, "Phiên đã thay đổi. Hãy tải lại.")
    return save(db, user.id, c.version, apply(s, c, now))
