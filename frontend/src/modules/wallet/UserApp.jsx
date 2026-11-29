import React, { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { ArrowDownLeft, ArrowRight, ArrowUpRight, Bell, BookUser, ChevronDown, FlaskConical, History, LayoutGrid, MessageCircle, Play, RotateCcw, ShieldAlert, ShieldCheck, Wallet as WalletIcon } from "lucide-react";
import { api, vnd, fmtTime, parseVnd, COND_VI } from "../../shared/api.js";
import { Empty, Layout } from "../../shared/Layout.jsx";
import { useLive } from "../../shared/useLive.js";
import { useNotifications } from "../notifications/useNotifications.js";
import ReceiptCheck from "./ReceiptCheck.jsx";
import ReturnCaseNotice from "../cases/ReturnCaseNotice.jsx";

const Chat = lazy(() => import("../assistant/Chat.jsx"));
const DyeLab = lazy(() => import("./DyeLab.jsx"));

const nav = [
  { id: "wallet", label: "Tổng quan", icon: LayoutGrid },
  { id: "dye", label: "Túi mực số", icon: FlaskConical },
  { id: "chat", label: "Trợ lý AI", icon: MessageCircle },
  { id: "notes", label: "Thông báo", icon: Bell },
];

function StrangerAlert({ txn, onOpenChat, onCheckReturn }) {
  return (
    <section className="alert" aria-label="Cảnh báo người lạ">
      <span className="tile warning"><ShieldAlert size={23} /></span>
      <div className="alert-body">
        <h2>Cảnh báo người lạ</h2>
        <p>Bạn vừa nhận <strong>{vnd(txn.amount)}</strong> từ <strong>{txn.counterparty_name}</strong> ({txn.counterparty_phone}).</p>
        <details className="alert-details">
          <summary>{txn.stranger_score}/5 dấu hiệu người lạ <ChevronDown size={15} /></summary>
          <ul>{Object.entries(COND_VI).filter(([key]) => txn.stranger_conditions[key]).map(([key, label]) => <li key={key}>{label}</li>)}</ul>
          {txn.note && <p className="small">Nội dung chuyển khoản · “{txn.note}”</p>}
        </details>
        <div className="row transfer-actions">
          {onOpenChat && <button className="secondary" onClick={() => onOpenChat(txn.id)}>Hỏi trợ lý ScamShield <ArrowRight size={16} /></button>}
          {onCheckReturn && <button className="secondary" onClick={() => onCheckReturn(txn.id)}>Kiểm tra người nhận tiền trả lại</button>}
        </div>
      </div>
    </section>
  );
}

function Directory() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(false);

  async function toggle(e) {
    const open = e.currentTarget.open;
    setExpanded(open);
    if (!open || data) return;
    setError("");
    try {
      const [contacts, friends] = await Promise.all([api.get("/wallet/contacts"), api.get("/wallet/friends")]);
      setData({ contacts, friends });
    } catch (error) {
      setError(error.message);
    }
  }

  return (
    <details className="card directory" onToggle={toggle}>
      <summary><BookUser size={19} /> Danh bạ và bạn bè</summary>
      {expanded && <div className="directory-grid">
        {error && <p className="error" role="alert">{error}</p>}
        {!data && !error && <p className="muted">Đang tải…</p>}
        {data && <>
          <div><h3>Danh bạ</h3>{data.contacts.length ? data.contacts.map((item, index) => <div key={index}>{item.phone}</div>) : <p className="muted">Chưa có liên hệ.</p>}</div>
          <div><h3>Bạn bè</h3>{data.friends.length ? data.friends.map((item, index) => <div key={index}><strong>{item.name}</strong> · {item.phone}</div>) : <p className="muted">Chưa có bạn bè.</p>}</div>
        </>}
      </div>}
    </details>
  );
}

function Wallet({ incoming, onOpenChat, onSimulate, demoBusy, returnTxnId, onReturnChange }) {
  const [info, setInfo] = useState(null);
  const [hist, setHist] = useState(null);
  const [to, setTo] = useState("");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [review, setReview] = useState(null);
  const [result, setResult] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const phoneInput = useRef(null);
  const reviewTitle = useRef(null);
  const returnTxn = incoming.find((txn) => txn.id === returnTxnId);

  const load = useCallback(async () => {
    try {
      const [wallet, history] = await Promise.all([api.get("/wallet/me"), api.get("/wallet/transactions")]);
      setInfo(wallet);
      setHist(history);
      setLoadError("");
    } catch (error) {
      setLoadError(error.message);
    }
  }, []);

  useEffect(() => { load(); }, [load]);
  useLive(["txn_incoming", "wallet_changed", "resync"], () => { load(); });

  useEffect(() => {
    if (review) reviewTitle.current?.focus();
    else if (returnTxnId != null) phoneInput.current?.focus();
  }, [returnTxnId, review]);

  function checkReturn(id) {
    if (sending.current) return;
    setReview(null);
    setResult(null);
    onReturnChange(id);
    phoneInput.current?.focus();
  }

  async function reviewTransfer(e) {
    e.preventDefault();
    if (sending.current || review || !info || info.flagged) return;
    setResult(null);
    const parsedAmount = parseVnd(amount);
    if (parsedAmount === null) {
      setResult({ text: "Nhập số tiền từ 1đ đến 1.000.000.000đ, ví dụ 1.250.000.", ok: false });
      return;
    }
    const phone = to.trim();
    const draft = { to_phone: phone, amount: parsedAmount, note: note.trim(), return_txn_id: returnTxnId };
    sending.current = true;
    setBusy(true);
    try {
      const preview = await api.post("/wallet/transfer/preview", draft);
      setReview({ draft, preview });
    } catch (error) {
      setResult({ text: error.message, ok: false });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  async function transfer() {
    if (sending.current || !review || exceedsRemaining || review.preview.return_check?.recipient_mismatch || !info || info.flagged) return;
    sending.current = true;
    setBusy(true);
    setResult(null);
    try {
      await api.post("/wallet/transfer", review.draft);
      setResult({ text: `Đã chuyển ${vnd(review.draft.amount)} đến ${review.preview.recipient_name}.`, ok: true });
      setReview(null);
      onReturnChange(null);
      setTo("");
      setAmount("");
      setNote("");
      await load();
    } catch (error) {
      const uncertain = !error.status || error.status >= 500;
      setResult({ text: uncertain ? "Chưa xác nhận được kết quả. Hãy kiểm tra lịch sử trước khi chuyển lại." : error.message, ok: false });
      setReview(null);
      if (uncertain) await load();
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  async function reportReturn() {
    if (sending.current || !review?.preview.return_check?.recipient_mismatch) return;
    const { to_phone, amount, return_txn_id } = review.draft;
    sending.current = true;
    setBusy(true);
    setResult(null);
    try {
      const report = await api.post("/cases", { txn_id: return_txn_id, return_attempt: { to_phone, amount } });
      setResult({ text: `Đã lưu lần đối chiếu vào ca #${report.id}.`, ok: true, txnId: return_txn_id });
      setReview(null);
      setTo("");
      setAmount("");
      setNote("");
      onReturnChange(null);
    } catch (error) {
      setResult({ text: error.message, ok: false });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  const returnCheck = review?.preview.return_check;
  const exceedsRemaining = returnCheck && review.draft.amount > returnCheck.remaining_amount;
  return (
    <>
      {loadError && <p className="error" role="alert">{loadError} <button className="link" onClick={load}>Thử lại</button></p>}
      <div className="overview-grid">
        <section className="wallet-hero shield-art">
          <span className="hero-label"><ShieldCheck size={16} /> TRỢ LÝ CHỐNG LỪA ĐẢO</span>
          <h2>Nhận tiền từ<br />người lạ?</h2>
          <p>Thử nhận 3 triệu đồng mô phỏng. Trợ lý sẽ mở giao dịch để bạn kiểm tra yêu cầu trả tiền.</p>
          <button onClick={onSimulate} disabled={Boolean(demoBusy)}><Play size={16} /> {demoBusy === "simulate" ? "Đang mô phỏng…" : "Mô phỏng kịch bản lừa đảo"}</button>
        </section>
        <section className="card balance" aria-label="Số dư ví">
          <div className="row"><span className="tile"><WalletIcon size={21} /></span><span className="balance-label">VÍ MÔ PHỎNG</span></div>
          <div><div className="muted">Số dư khả dụng</div>{info ? <div className="big">{vnd(info.balance)}</div> : <p className="balance-loading">{loadError ? "Chưa tải được số dư" : "Đang tải số dư…"}</p>}</div>
          {info && <div className="balance-owner">{info.name} <span>·</span> •••• {info.phone.slice(-4)}</div>}
        </section>
      </div>
      {incoming.filter((txn) => txn.stranger_alert).slice(0, 3).map((txn) => <StrangerAlert key={txn.id} txn={txn} onOpenChat={onOpenChat} onCheckReturn={checkReturn} />)}
      <div className="wallet-work">
        <div className="wallet-records">
          <ReceiptCheck />
          <section className="card history-card">
            <div className="section-heading"><span className="tile"><History size={21} /></span><div><h2>Lịch sử giao dịch</h2><p className="muted">Tiền đến và đi trong ví.</p></div></div>
            {!hist && !loadError && <p className="muted">Đang tải giao dịch…</p>}
            {hist?.length === 0 && <Empty icon={WalletIcon} title="Chưa có giao dịch" />}
            {hist?.map((txn) => (
              <div className="txn" key={txn.id}>
                <span className={`tile ${txn.direction === "in" ? "green" : ""}`}>{txn.direction === "in" ? <ArrowDownLeft size={18} /> : <ArrowUpRight size={18} />}</span>
                <div className="txn-info">
                  <strong>{txn.direction === "in" ? "Nhận từ" : "Chuyển cho"} {txn.counterparty_name}</strong>
                  <div className="muted small">#{txn.id} · {txn.counterparty_phone} · {fmtTime(txn.created_at)}</div>
                  {txn.note && <div className="small">“{txn.note}”</div>}
                  {txn.direction === "in" && <button type="button" className="link" disabled={busy} onClick={() => checkReturn(txn.id)}>Đối chiếu hoàn tiền #{txn.id}</button>}
                  {txn.direction === "out" && <button type="button" className="link" onClick={() => onOpenChat(txn.id)}>Hỏi AI về khoản đã chuyển #{txn.id}</button>}
                </div>
                <strong className={txn.direction}>{txn.direction === "in" ? "+" : "−"}{vnd(txn.amount)}</strong>
              </div>
            ))}
          </section>
          <Directory />
        </div>
        <section className="card transfer-card">
          <div className="section-heading"><span className="tile"><ArrowUpRight size={21} /></span><div><h2>Chuyển tiền</h2><p className="muted">Gửi tiền giữa các tài khoản mô phỏng.</p></div></div>
          <form onSubmit={reviewTransfer} onChange={() => setResult(null)}>
            {returnTxn && <ReturnCaseNotice key={returnTxn.id} txnId={returnTxn.id} onOpenChat={onOpenChat} busy={busy} />}
            {returnCheck?.recipient_mismatch ? (
              <div className="transfer-submit">
                <div className="alert return-warning">
                  <h3 ref={reviewTitle} tabIndex={-1}>Người nhận khác người đã gửi tiền</h3>
                  <div><strong>Khoản đã nhận</strong><br />{vnd(returnCheck.original_amount)} từ {returnCheck.sender_name} ({returnCheck.sender_phone})</div>
                  <div><strong>Khoản định gửi</strong><br />{vnd(review.draft.amount)} đến {review.preview.recipient_name} ({review.preview.recipient_phone})</div>
                  <p>Chưa có tiền rời ví. Hãy gửi cho nhân viên kiểm tra nếu có người yêu cầu bạn chuyển trả.</p>
                </div>
                <div className="row transfer-actions">
                  <button type="button" onClick={reportReturn} disabled={busy}>{busy ? "Đang gửi…" : "Gửi cho nhân viên kiểm tra"}</button>
                  <button type="button" className="secondary" onClick={() => setReview(null)} disabled={busy}>Chỉnh sửa</button>
                </div>
              </div>
            ) : review ? (
              <div className="transfer-submit">
                <div><strong ref={reviewTitle} tabIndex={-1}>{exceedsRemaining ? "Số tiền yêu cầu vượt phần còn có thể hoàn" : `Xác nhận chuyển ${vnd(review.draft.amount)}`}</strong><div>Người nhận: {review.preview.recipient_name} ({review.preview.recipient_phone})</div>{review.draft.note && <div>Nội dung: {review.draft.note}</div>}</div>
                {returnCheck && <div className="return-context small"><strong>Giao dịch #{review.draft.return_txn_id} · Đã nhận {vnd(returnCheck.original_amount)}</strong><div>Đã hoàn qua đối chiếu: {vnd(returnCheck.returned_amount)}</div><div>Còn có thể hoàn: {vnd(returnCheck.remaining_amount)}</div></div>}
                {returnCheck && <p className="small muted">Người nhận trùng người gửi khoản tiền đã chọn. Nếu bạn đang bị thúc ép chuyển trả, hãy nhờ nhân viên xác minh trước.</p>}
                <div className="row transfer-actions">
                  {!exceedsRemaining && <button type="button" onClick={transfer} disabled={busy || info?.flagged}>{busy ? "Đang chuyển…" : "Xác nhận chuyển"} <ArrowRight size={16} /></button>}
                  <button type="button" className="secondary" onClick={() => setReview(null)} disabled={busy}>Chỉnh sửa</button>
                </div>
              </div>
            ) : (
              <>
                {returnTxn && <div className="return-context small"><strong>Đang đối chiếu giao dịch #{returnTxn.id}</strong><div>{vnd(returnTxn.amount)} từ {returnTxn.counterparty_name} ({returnTxn.counterparty_phone})</div><button type="button" className="link" disabled={busy} onClick={() => onReturnChange(null)}>Quay về chuyển tiền thông thường</button></div>}
                <div className="transfer-fields">
                  <div><label htmlFor="transfer-phone">Số điện thoại người nhận</label><input ref={phoneInput} id="transfer-phone" type="tel" value={to} onChange={(e) => setTo(e.target.value)} inputMode="tel" maxLength={20} placeholder="VD 0901000002" disabled={busy} required /></div>
                  <div><label htmlFor="transfer-amount">Số tiền (đ)</label><input id="transfer-amount" value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="numeric" placeholder="VD 1.250.000" disabled={busy} required /></div>
                </div>
                <label htmlFor="transfer-note">Nội dung (không bắt buộc)</label>
                <div className="transfer-submit"><input id="transfer-note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="VD Tiền ăn trưa" disabled={busy} /><button disabled={busy || !info || info.flagged}>{busy ? "Đang kiểm tra…" : "Kiểm tra giao dịch"} <ArrowRight size={16} /></button></div>
              </>
            )}
            {info?.flagged && <div className="error" role="alert">Tài khoản đang bị hạn chế chuyển tiền.</div>}
            {result && <div className={result.ok ? "ok" : "error"} role={result.ok ? "status" : "alert"}>{result.text}</div>}
            {result?.txnId && <button type="button" className="link" onClick={() => onOpenChat(result.txnId)}>Xem ca trong Trợ lý AI</button>}
          </form>
        </section>
      </div>
    </>
  );
}

export default function UserApp({ me, onLogout }) {
  const [tab, setTab] = useState("wallet");
  const [incoming, setIncoming] = useState([]);
  const [outgoing, setOutgoing] = useState([]);
  const [dyeOrigin, setDyeOrigin] = useState(null);
  const [protectedTransfers, setProtectedTransfers] = useState([]);
  const [reporting, setReporting] = useState(false);
  const [chatTxn, setChatTxn] = useState(null);
  const [pendingAlert, setPendingAlert] = useState(null);
  const [returnTxnId, setReturnTxnId] = useState(null);
  const [canReset, setCanReset] = useState(false);
  const [riskByTxn, setRiskByTxn] = useState({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [incomingError, setIncomingError] = useState("");
  const [seenNote, setSeenNote] = useState(0);
  const latestIncoming = useRef(null);
  const notes = useNotifications();
  const unread = notes.filter((note) => note.id > seenNote).length;

  const reload = useCallback(async () => {
    const txns = await api.get("/transactions/incoming");
    setIncoming(txns);
    setIncomingError("");
    const previous = latestIncoming.current;
    const alert = previous === null ? null : txns.find((txn) => txn.id > previous && txn.stranger_alert);
    latestIncoming.current = Math.max(previous ?? 0, txns[0]?.id ?? 0);
    if (alert) setPendingAlert(alert.id);
    return txns;
  }, []);

  // Không hỏi định kỳ: tải khi mở trang, khi có tiền đến (server đẩy) hoặc khi quay lại tab
  const refresh = useCallback(() => reload().catch((err) => setIncomingError(err.message)), [reload]);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    const controller = new AbortController();
    api.get("/demo/capabilities", { signal: controller.signal })
      .then(({ reset_enabled }) => setCanReset(reset_enabled))
      .catch(() => {});
    return () => controller.abort();
  }, []);
  useLive(["txn_incoming", "resync"], () => { refresh(); });
  useLive(["reset"], () => window.location.reload());
  useEffect(() => {
    if (tab !== "chat") return;
    const controller = new AbortController();
    api.get("/wallet/transactions?direction=out", {signal:controller.signal})
      .then(setOutgoing)
      .catch(err => {if (!controller.signal.aborted) setError(err.message);});
    return () => controller.abort();
  }, [tab]);

  function loadProtectedTransfers() {
    if (tab === "chat") api.get("/demo/dye/sent").then(setProtectedTransfers).catch(err => setError(err.message));
  }
  useEffect(loadProtectedTransfers, [tab]);
  useLive(["dye_changed", "resync"], loadProtectedTransfers);

  async function reportProtectedTransfer(row) {
    setReporting(true);
    setError("");
    try {
      await api.post(`/demo/dye/sent/${row.id}/report`, {action:"report", version:row.version});
      loadProtectedTransfers();
    } catch (err) { setError(err.message); }
    finally { setReporting(false); }
  }

  useEffect(() => {
    if (tab === "notes" && notes[0]) setSeenNote(notes[0].id);
  }, [tab, notes]);

  function openChat(id) {
    setPendingAlert(previous => previous === id ? null : previous);
    setChatTxn(id);
    setTab("chat");
  }

  function openReturnCheck(id) {
    setReturnTxnId(id);
    setTab("wallet");
  }

  async function openProtectedReturn(txn) {
    setError("");
    try {
      await api.post("/cases", {txn_id:txn.id});
      setDyeOrigin(txn);
      setTab("dye");
    } catch (err) { setError(err.message); }
  }

  async function simulate() {
    setBusy("simulate");
    setError("");
    try {
      const result = await api.post("/demo/simulate");
      if (!result.txn_id) throw new Error(result.error || "Không tạo được giao dịch mô phỏng.");
      await reload();
      if (result.alert) openChat(result.txn_id);
      else setTab("wallet");
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy("");
    }
  }

  async function resetDemo() {
    if (!window.confirm("Đặt lại toàn bộ dữ liệu demo? Mọi người đang dùng thử cũng bị ảnh hưởng.")) return;
    setBusy("reset");
    setError("");
    try {
      await api.post("/demo/reset");
      window.location.reload();
    } catch (error) {
      setError(error.message);
      setBusy("");
    }
  }

  const chatTransactions = [...incoming, ...outgoing];
  const selectedTxn = chatTransactions.find((txn) => txn.id === chatTxn) || chatTransactions[0];
  const currentAlert = selectedTxn?.stranger_alert ? selectedTxn : null;
  const title = nav.find((item) => item.id === tab).label;
  const latest = notes[0];

  return (
    <Layout me={me} nav={nav} active={tab} onNavigate={(next) => { setError(""); setDyeOrigin(null); setTab(next); }} onLogout={onLogout} title={title} notificationCount={unread}>
      {unread > 0 && tab !== "notes" && <button className="notification-strip secondary" onClick={() => setTab("notes")}><Bell size={17} /><span>{latest.title}</span><ArrowRight size={17} /></button>}
      <div className="page-heading">
        <div><h1>{tab === "wallet" ? `Xin chào, ${me.name}` : title}</h1><p className="muted">{tab === "wallet" ? "Theo dõi giao dịch và kiểm tra những khoản tiền đáng ngờ." : tab === "chat" ? "Phân tích tin nhắn và ảnh chụp liên quan đến giao dịch." : tab === "dye" ? "Xem trạng thái khoản chuyển mô phỏng của bạn và báo cho nhân viên nếu bạn bị ép chuyển tiền." : "Cập nhật và phản hồi từ nhân viên hỗ trợ."}</p></div>
        {tab === "wallet" && canReset && <button className="secondary reset-button" onClick={resetDemo} disabled={Boolean(busy)}><RotateCcw size={16} /> {busy === "reset" ? "Đang đặt lại…" : "Đặt lại dữ liệu demo"}</button>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {incomingError && <p className="error" role="alert">Chưa cập nhật được giao dịch đến. {incomingError}</p>}
      {pendingAlert && !(tab === "chat" && selectedTxn?.id === pendingAlert) &&
        <p role="status">Có khoản tiền mới từ người lạ. <button className="link" onClick={() => openChat(pendingAlert)}>Xem giao dịch #{pendingAlert}</button></p>}
      <Suspense fallback={<p role="status">Đang tải nội dung…</p>}>
      {tab === "dye" && <DyeLab key={dyeOrigin?.id ?? "demo"} origin={dyeOrigin} onOpenChat={openChat}/>}
      {tab === "wallet" && <Wallet incoming={incoming} onOpenChat={openChat} onSimulate={simulate} demoBusy={busy} returnTxnId={returnTxnId} onReturnChange={setReturnTxnId} />}
      {tab === "chat" && <>
        {currentAlert && <StrangerAlert txn={currentAlert} onCheckReturn={openReturnCheck} />}
        {selectedTxn && protectedTransfers.filter(row => row.txn_id === selectedTxn.id).map(row =>
          <section className="card" key={row.id}>
            <p>Khoản chuyển có bảo vệ #{row.id} · {vnd(row.amount)}</p>
            {row.phase === "active" ? <button disabled={reporting} onClick={()=>reportProtectedTransfer(row)}>Tôi bị ép chuyển tiền · #{row.id}</button>
              : <p role="status">{{review:"Đang chờ xác minh", recovered:"Đã hoàn tiền", paid:"Đã thanh toán", released:"Đã thanh toán"}[row.phase]}</p>}
          </section>)}
        {selectedTxn ? <Chat txns={chatTransactions} selectedTxn={selectedTxn.id} onSelectTxn={setChatTxn} risk={riskByTxn[selectedTxn.id]} onRisk={(risk) => setRiskByTxn((previous) => ({ ...previous, [selectedTxn.id]: risk }))} onCheckReturn={!currentAlert && selectedTxn.direction === "in" ? openReturnCheck : null} onProtectedReturn={currentAlert ? ()=>openProtectedReturn(selectedTxn) : null} /> : <section className="card"><Empty icon={MessageCircle} title="Chưa có giao dịch để phân tích">Tạo một giao dịch mô phỏng để thử trợ lý.</Empty><div className="center"><button disabled={Boolean(busy)} onClick={simulate}><FlaskConical size={17} /> Mô phỏng kịch bản lừa đảo</button></div></section>}
      </>}
      </Suspense>
      {tab === "notes" && <section className="card">
        {notes.length === 0 && <Empty icon={Bell} title="Chưa có thông báo">Phản hồi của nhân viên sẽ hiển thị tại đây.</Empty>}
        {notes.map((note) => <article className={`note ${note.type}`} key={note.id}><span className="tile"><Bell size={18} /></span><div><strong>{note.title}</strong>{note.body && <p>{note.body}</p>}<div className="muted small">{fmtTime(note.created_at)}</div></div></article>)}
      </section>}
    </Layout>
  );
}
