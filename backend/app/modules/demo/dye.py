"""Sổ cái khép kín cho một lượt trình diễn. Mỗi chủ ví có một phiên độc lập."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Integer, JSON, String, func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.identity import User, require_role
from app.modules.cases import open_case_for
from app.modules.notifications import push
from app.modules.wallet import Transaction, return_is_blocked
from app.shared.db import Base, get_db

router = APIRouter(prefix="/dye")
owner = require_role("user")
investigator = require_role("staff")
PEERS = "BCDEFG"


class Run(Base):
    __tablename__ = "demo_dye_runs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    state: Mapped[dict] = mapped_column(JSON)


class Command(BaseModel):
    action: Literal["start", "split", "move", "exit", "release", "recover", "reset", "report", "verify"]
    version: int = Field(ge=0)
    txn_id: int | None = Field(default=None, gt=0)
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


class Dossier(Base):
    __tablename__ = "demo_dye_dossiers"
    id: Mapped[int] = mapped_column(primary_key=True)
    lot: Mapped[str] = mapped_column(String(64), unique=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    receiver_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    snapshot: Mapped[dict] = mapped_column(JSON)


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
    else:
        raise HTTPException(409, "Thao tác không phù hợp với trạng thái phiên.")
    return s


def record_dossier(db, user_id, state, version):
    lot = state.get("taint_id") or state.get("receipt_id")
    if not lot:
        return None
    case = db.scalar(select(Dossier).where(Dossier.lot == lot))
    if case is None:
        staff_id = None
        if state["taint_id"]:
            linked = open_case_for(db, user_id, state["txn_id"]) if state.get("txn_id") else None
            staff_id = linked.assigned_staff if linked else None
            if staff_id is None:
                staff_id = db.scalar(select(User.id).where(User.role == "staff")
                                     .order_by(User.id).limit(1))
            if staff_id is None:
                raise HTTPException(503, "Chưa có nhân viên tiếp nhận hồ sơ.")
        case = Dossier(lot=lot, sender_id=user_id, receiver_id=state.get("receiver_id"), staff_id=staff_id)
        db.add(case)
    case.snapshot = {**state, "version": version}
    db.flush()
    return case


def migrate_dye_runs(db):
    for row in db.scalars(select(Run)):
        if row.state.get("taint_id") and not db.scalar(select(Dossier.id).where(Dossier.lot == row.state["taint_id"])):
            record_dossier(db, row.user_id, row.state, row.version)
    db.commit()


def save(db, user_id, version, state, *, check_return=False):
    if version == 0:
        stmt = insert(Run).values(user_id=user_id, version=1, state=state).on_conflict_do_nothing()
    else:
        stmt = update(Run).where(Run.user_id == user_id, Run.version == version).values(version=version + 1, state=state)
    if db.execute(stmt).rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Phiên đã thay đổi. Hãy tải lại.")
    if check_return and return_is_blocked(db, state["txn_id"]):
        db.rollback()
        raise HTTPException(409, "Nhân viên đã chặn chuyển trả cho giao dịch này.")
    case = record_dossier(db, user_id, state, version + 1)
    db.commit()
    notify_change(user_id, state, version + 1, case)
    return {**state, "version": version + 1}


def notify_change(user_id, state, version, case):
    push(user_id, "dye_changed", {"version": version, "phase": state["phase"], "case_id": case.id if case else None})
    if case and case.staff_id:
        push(case.staff_id, "dye_changed", {"case_id": case.id})
    if case and case.receiver_id:
        push(case.receiver_id, "dye_received", {})


def save_dossier(db, case, version, state, *, check_return=False):
    snapshot = {**state, "version": version + 1}
    stmt = update(Dossier).where(Dossier.id == case.id, func.json_extract(Dossier.snapshot, "$.version") == version)
    if db.execute(stmt.values(snapshot=snapshot)).rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Hồ sơ đã thay đổi. Hãy tải lại.")
    if check_return and return_is_blocked(db, state["txn_id"]):
        db.rollback()
        raise HTTPException(409, "Nhân viên đã chặn thanh toán cho giao dịch này.")
    db.commit()
    notify_change(case.sender_id, state, version + 1, case)
    return snapshot


def current(db, user_id, now):
    row = db.get(Run, user_id)
    if row is None:
        return {**initial(), "version": 0}
    state = row.state.copy()
    if state["phase"] == "active" and now >= datetime.fromisoformat(state["expires"]):
        review(state, False)
        return save(db, user_id, row.version, state)
    return {**state, "version": row.version}


def sender_view(s):
    settlement = s.get("settlement") or {}
    return {"version": s["version"], "phase": s["phase"], "balance": s["balance"],
            "amount": s["edges"][0]["amount"] if s["edges"] else 0,
            "transfer_note": s.get("transfer_note"), "expires": s.get("expires"),
            "refunded": settlement.get("amount", s["edges"][0]["amount"]) if s["phase"] == "recovered" else 0}


def dossier_state(db, case, now):
    latest = current(db, case.sender_id, now)
    if (latest.get("taint_id") or latest.get("receipt_id")) == case.lot:
        return latest, True
    snapshot = case.snapshot.copy()
    if snapshot["phase"] == "active" and now >= datetime.fromisoformat(snapshot["expires"]):
        review(snapshot, False)
        return save_dossier(db, case, snapshot["version"], snapshot), False
    return snapshot, False


@router.get("")
def read(user: User = Depends(owner), db: Session = Depends(get_db)):
    return sender_view(current(db, user.id, datetime.now(timezone.utc)))


@router.post("")
def act(c: Command, user: User = Depends(owner), db: Session = Depends(get_db)):
    if c.action not in ("start", "report", "reset"):
        raise HTTPException(403, "Thao tác này không dành cho người gửi.")
    now = datetime.now(timezone.utc)
    s = current(db, user.id, now)
    if s.pop("version") != c.version:
        raise HTTPException(409, "Phiên đã thay đổi. Hãy tải lại.")
    txn = None
    if c.action == "start" and c.txn_id is not None:
        txn = db.get(Transaction, c.txn_id)
        if txn is None or txn.receiver_id != user.id:
            raise HTTPException(404, "Không tìm thấy khoản tiền đến.")
        if c.amount > txn.amount:
            raise HTTPException(400, "Số tiền vượt khoản đã nhận.")
    state = apply(s, c, now)
    if c.action == "start" and state["edges"]:
        recipient = "user_demo" if user.username == "friend_demo" else "friend_demo"
        state["receiver_id"] = txn.sender_id if txn else db.scalar(select(User.id).where(User.username == recipient, User.role == "user"))
        state["txn_id"] = txn.id if txn else None
        state["receipt_id"] = uuid4().hex
    elif txn:
        state["txn_id"] = txn.id
    return sender_view(save(db, user.id, c.version, state, check_return=txn is not None))


@router.get("/sent")
def sent(user: User = Depends(owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(Dossier).where(Dossier.sender_id == user.id).order_by(Dossier.id.desc())).all()
    return [{"id": row.id, "txn_id": row.snapshot.get("txn_id"), **sender_view(row.snapshot)} for row in rows]


@router.post("/sent/{case_id}/report")
def report(case_id: int, c: Command, user: User = Depends(owner), db: Session = Depends(get_db)):
    case = db.scalar(select(Dossier).where(Dossier.id == case_id, Dossier.sender_id == user.id))
    if case is None:
        raise HTTPException(404, "Không tìm thấy khoản chuyển.")
    now = datetime.now(timezone.utc)
    state, latest = dossier_state(db, case, now)
    if c.action != "report" or c.version != state.pop("version"):
        raise HTTPException(409, "Giao dịch đã thay đổi. Hãy tải lại.")
    apply(state, c, now)
    saved = save(db, user.id, c.version, state) if latest else save_dossier(db, case, c.version, state)
    return sender_view(saved)


@router.get("/received")
def received(user: User = Depends(owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(Dossier).where(Dossier.receiver_id == user.id).order_by(Dossier.id.desc()))
    return [{"receipt": r.id, "amount": r.snapshot["edges"][0]["amount"],
             "status": {"released": "settled", "paid": "settled", "recovered": "reversed"}.get(r.snapshot["phase"], "pending")}
            for r in rows]


@router.get("/staff")
def queue(staff: User = Depends(investigator), db: Session = Depends(get_db)):
    rows = db.execute(select(Dossier, User.name).join(User, User.id == Dossier.sender_id)
                      .where(Dossier.staff_id == staff.id).order_by(Dossier.id.desc()))
    return [{"id": r.id, "sender": name, "phase": r.snapshot["phase"]} for r, name in rows]


def assigned(db, case_id, staff_id):
    case = db.scalar(select(Dossier).where(Dossier.id == case_id, Dossier.staff_id == staff_id))
    if case is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ được giao.")
    return case


@router.get("/staff/{case_id}")
def detail(case_id: int, staff: User = Depends(investigator), db: Session = Depends(get_db)):
    case = assigned(db, case_id, staff.id)
    state, _ = dossier_state(db, case, datetime.now(timezone.utc))
    linked = open_case_for(db, case.sender_id, state["txn_id"]) if state.get("txn_id") else None
    return {**state, **({"linked_case_id": linked.id} if linked else {})}


@router.post("/staff/{case_id}")
def investigate(case_id: int, c: Command, staff: User = Depends(investigator), db: Session = Depends(get_db)):
    case = assigned(db, case_id, staff.id)
    if c.action not in ("split", "move", "release", "exit", "recover", "verify"):
        raise HTTPException(403, "Thao tác không dành cho nhân viên.")
    now = datetime.now(timezone.utc)
    state, latest = dossier_state(db, case, now)
    if state.get("taint_id") != case.lot or state.pop("version") != c.version:
        raise HTTPException(409, "Hồ sơ đã thay đổi. Hãy tải lại.")
    state = apply(state, c, now)
    state.setdefault("staff_actions", []).append({"staff_id": staff.id, "action": c.action, "at": now.isoformat()})
    check_return = c.action == "verify" and bool(state.get("txn_id"))
    if latest:
        return save(db, case.sender_id, c.version, state, check_return=check_return)
    return save_dossier(db, case, c.version, state, check_return=check_return)
