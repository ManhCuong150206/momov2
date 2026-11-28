import React, { useEffect, useRef, useState } from "react";
import { ChartNoAxesColumnIncreasing, ImagePlus, MessageCircle, Send, UserRoundCheck, X } from "lucide-react";
import { api, displayRiskScore, fmtTime, vnd, LEVEL_VI, IMG_LABEL_VI } from "../../shared/api.js";
import { useLive } from "../../shared/useLive.js";

const CASE_STAGES = {
  received: "Đã tiếp nhận hồ sơ",
  in_progress: "Nhân viên đã bắt đầu kiểm tra",
  done: "Đã có kết luận",
};

function CaseProgress({ currentCase }) {
  const progress = currentCase.progress || [];
  return (
    <div className="support-status">
      <p>Hồ sơ <strong>#{currentCase.id}</strong></p>
      {progress.length > 0 && <ol className="case-progress" aria-label="Tiến độ hồ sơ" aria-live="polite">
        {progress.map(({ stage, at }, index) => (
          <li key={stage} aria-current={index === progress.length - 1 ? "step" : undefined}>
            <strong>{CASE_STAGES[stage]}</strong>
            {at && <time className="small muted" dateTime={at}>{fmtTime(at)}</time>}
          </li>
        ))}
      </ol>}
    </div>
  );
}

export function RiskCard({ risk }) {
  if (!risk) return null;
  const score = displayRiskScore(risk.score);
  return (
    <div className={`risk ${risk.level}`}>
      <div className="row between">
        <strong>Mức rủi ro: {LEVEL_VI[risk.level]}</strong><strong>{score}/100</strong>
      </div>
      <div className="meter" role="meter" aria-label="Điểm rủi ro" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score}>
        <div style={{ width: `${score}%` }} />
      </div>
      {risk.overrides?.map((item) => <p className="small" key={item}>{item}</p>)}
      <div className="small muted">Yếu tố đóng góp vào điểm</div>
      {risk.contributions?.filter((item) => item.points > 0.5).map((item) => (
        <div className="contrib" key={item.factor}><span>{item.label}</span><strong>+{item.points.toFixed(1)}</strong></div>
      ))}
      {risk.matched_terms?.length > 0 && <p className="small">Từ khóa đáng ngờ: {risk.matched_terms.join(", ")}</p>}
      {risk.image && <p className="small">Ảnh: {IMG_LABEL_VI[risk.image.cnn_label] || "chưa phân loại"}{risk.image.ocr_text ? ` · Đã đọc chữ (${risk.image.ocr_engine})` : " · Chưa đọc được chữ"}</p>}
      {risk.sources?.some((s) => s.url?.startsWith("https://")) && (
        <div className="small">
          <div className="muted">Tham khảo</div>
          {risk.sources.filter((s) => s.url?.startsWith("https://")).map((s) => (
            <div key={s.url}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.title || s.url}</a></div>
          ))}
        </div>
      )}
    </div>
  );
}

function Conversation({ txnId, onBusy, risk, onRisk }) {
  const [messages, setMessages] = useState([]);
  const [currentCase, setCurrentCase] = useState(null);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const thread = useRef(null);
  const fileInput = useRef(null);
  const loadCaseRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    const opts = { signal: controller.signal };
    api.get(`/assistant/history?txn_id=${txnId}`, opts)
      .then((history) => setMessages(history.map(({ role, content }) => ({ role, content }))))
      .catch((err) => { if (!controller.signal.aborted) setError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    let latestRequest = 0;
    const loadCase = () => {
      const request = ++latestRequest;
      return api.get("/cases/mine", opts)
        .then((cases) => {
          if (!controller.signal.aborted && request === latestRequest) {
            setCurrentCase(cases.find((item) => item.txn_id === txnId) || null);
          }
        })
        .catch(() => {});
    };
    loadCase();
    loadCaseRef.current = loadCase;
    return () => { controller.abort(); loadCaseRef.current = null; };
  }, [txnId]);

  // Trạng thái ca chỉ tải lại khi server báo ca đổi hoặc có thông báo mới (không hỏi định kỳ)
  useLive(["case_changed", "notification", "resync"], () => { loadCaseRef.current?.(); });

  useEffect(() => {
    const region = thread.current;
    if (region) region.scrollTop = region.scrollHeight;
  }, [messages]);

  function pickFile(next) {
    setError("");
    if (next && (!["image/png", "image/jpeg"].includes(next.type) || next.size > 5 * 1024 * 1024)) {
      setError("Chọn ảnh PNG hoặc JPEG có dung lượng tối đa 5 MB.");
      next = null;
    }
    setFile(next);
    setConsent(false);
    if (fileInput.current) fileInput.current.value = "";
  }

  async function send(e) {
    e.preventDefault();
    if (busy || loading || (!text.trim() && !file)) return;
    if (file && !consent) {
      setError("Vui lòng đồng ý cho hệ thống xử lý ảnh trước khi gửi.");
      return;
    }
    setError("");
    setBusy("analysis");
    onBusy(true);
    const mine = [text, file?.name].filter(Boolean).join("\n");
    setMessages((items) => [...items, { role: "user", content: mine }, { role: "assistant", content: "" }]);
    try {
      await api.chat({ message: text, txnId, consent, file }, {
        risk: (result) => {
          onRisk(result);
          if (result.case_id) {
            setCurrentCase((item) => item?.id === result.case_id ? item : { id: result.case_id });
            loadCaseRef.current?.();
          }
        },
        token: (piece) => setMessages((items) => [...items.slice(0, -1), { role: "assistant", content: items.at(-1).content + piece }]),
      });
      setText("");
      pickFile(null);
    } catch (err) {
      setError(err.message);
      setMessages((items) => items.slice(0, -2));
    } finally {
      setBusy("");
      onBusy(false);
    }
  }

  async function sendToStaff() {
    setBusy("staff");
    onBusy(true);
    setError("");
    try {
      const result = await api.post("/cases", { txn_id: txnId });
      setCurrentCase((item) => item?.id === result.id ? item : result);
      setMessages((items) => [...items, { role: "system", content: `Đã gửi ca #${result.id}. Bạn sẽ nhận phản hồi trong mục Thông báo.` }]);
      await loadCaseRef.current?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
      onBusy(false);
    }
  }

  return (
    <div className="chat">
      <section className="card chat-main">
        <div className="section-heading chat-heading">
          <span className="tile"><MessageCircle size={21} /></span><div><h2>Hội thoại</h2><p className="muted">Gửi tin nhắn hoặc ảnh cần kiểm tra.</p></div>
          {risk && <a href="#risk-result" className={`tag ${risk.level} mobile-risk-link`}>Rủi ro {LEVEL_VI[risk.level].toLowerCase()}</a>}
        </div>
        {currentCase?.banner && <div role="status" className={`banner ${currentCase.decision}`}>{currentCase.decision === "low" ? "Độ nguy hiểm thấp" : currentCase.banner}</div>}
        <div className="messages" ref={thread} role="region" aria-label="Nội dung hội thoại" tabIndex={0}>
          {loading && <p className="muted">Đang tải hội thoại…</p>}
          {!loading && messages.length === 0 && <div className="bubble assistant">Bạn có thể dán nội dung như “Tôi chuyển nhầm, hãy gửi lại tiền vào tài khoản khác” hoặc đính kèm ảnh chụp tin nhắn.</div>}
          {messages.map((item, i) => <div key={i} className={`bubble ${item.role}`}>{item.content || (item.role === "user" ? "Đã gửi ảnh đính kèm" : "Đang tạo phản hồi…")}</div>)}
        </div>
        <form onSubmit={send} className="composer">
          <label htmlFor="chat-text">Tin nhắn cần phân tích</label>
          <textarea id="chat-text" rows={3} value={text} placeholder="Dán hoặc nhập tin nhắn bạn nhận được…" onChange={(e) => setText(e.target.value)} disabled={Boolean(busy)} />
          <input type="file" accept="image/png,image/jpeg" hidden ref={fileInput} onChange={(e) => pickFile(e.target.files[0])} aria-label="Ảnh cần phân tích" />
          <div className="row between">
            <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => fileInput.current?.click()}><ImagePlus size={17} /> Đính kèm ảnh</button>
            <button disabled={Boolean(busy) || loading || (!text.trim() && !file)}>{busy === "analysis" ? "Đang phân tích…" : "Phân tích"} <Send size={16} /></button>
          </div>
          {file && <>
            <div className="row file-name"><span>{file.name}</span><button type="button" className="link" aria-label="Bỏ ảnh đính kèm" disabled={Boolean(busy)} onClick={() => pickFile(null)}><X size={16} /></button></div>
            <label className="consent"><input type="checkbox" disabled={Boolean(busy)} checked={consent} onChange={(e) => setConsent(e.target.checked)} /> Tôi đồng ý để ScamShield đọc chữ và phân tích ảnh nhằm đánh giá rủi ro. Nhân viên có thể xem ảnh nếu giao dịch được gửi thành ca cần xác minh.</label>
          </>}
          {error && <p className="error" role="alert">{error}</p>}
          {!file && (
            <p className="small muted">
              Ảnh mẫu để thử (dữ liệu giả):{" "}
              {[["mau_wrong", "chuyển nhầm"], ["mau_threat", "đe dọa"], ["mau_fake_receipt", "biên lai giả"], ["mau_normal", "bình thường"]].map(([f, label], i) => (
                <span key={f}>{i > 0 && " · "}<a href={`/samples/${f}.png`} download>{label}</a></span>
              ))}
            </p>
          )}
        </form>
      </section>
      <aside className="chat-side" aria-label="Phân tích và hỗ trợ">
        <section id="risk-result" className="card" tabIndex={-1} aria-label="Kết quả đánh giá rủi ro">
          <div className="section-heading"><span className="tile"><ChartNoAxesColumnIncreasing size={20} /></span><h2>Đánh giá rủi ro</h2></div>
          {risk ? <RiskCard risk={risk} /> : currentCase?.risk_level ? (
            <p>Mức rủi ro ghi nhận trong ca <strong>#{currentCase.id}</strong> <span className={`tag ${currentCase.risk_level}`}>{LEVEL_VI[currentCase.risk_level]}</span></p>
          ) : <p className="muted">Điểm và các dấu hiệu sẽ xuất hiện sau khi bạn gửi tin nhắn hoặc ảnh.</p>}
          {risk && <p className="small muted" style={{ marginTop: 8 }}>Kết quả tự động cần được xác minh khi có nghi ngờ.</p>}
        </section>
        <section className="card">
          <div className="section-heading"><span className="tile"><UserRoundCheck size={20} /></span><h2>Nhân viên hỗ trợ</h2></div>
          {currentCase && <CaseProgress currentCase={currentCase} />}
          <button className="secondary" disabled={Boolean(busy) || loading} onClick={sendToStaff}>{busy === "staff" ? "Đang gửi…" : currentCase ? "Cập nhật ca gửi nhân viên" : "Gửi cho nhân viên kiểm tra"}</button>
        </section>
      </aside>
    </div>
  );
}

export default function Chat({ txns, selectedTxn, onSelectTxn, risk, onRisk, onCheckReturn, onProtectedReturn }) {
  const txnId = txns.some((item) => item.id === selectedTxn) ? selectedTxn : txns[0]?.id;
  const [busy, setBusy] = useState(false);
  return (
    <>
      <div className="card chat-transaction">
        <label htmlFor="chat-transaction">Giao dịch đang kiểm tra</label>
        <select id="chat-transaction" value={txnId} disabled={busy} onChange={(e) => onSelectTxn(Number(e.target.value))}>
          {txns.map((item) => <option key={item.id} value={item.id}>#{item.id} · {vnd(item.amount)} {item.direction === "out" ? "gửi đến" : "nhận từ"} {item.counterparty_name}</option>)}
        </select>
        {onCheckReturn && <button className="secondary" disabled={busy} onClick={() => onCheckReturn(txnId)}>Kiểm tra người nhận tiền trả lại</button>}
        {onProtectedReturn && <button className="secondary" disabled={busy} onClick={onProtectedReturn}>Thử chuyển trả với Túi mực số</button>}
        {txns.find(item=>item.id === txnId)?.direction === "out" && <p className="muted">Nếu nghi bị lừa, bạn có thể gửi hồ sơ tra soát ngay. Giao dịch đã thanh toán cần được nhân viên kiểm tra.</p>}
      </div>
      <Conversation key={txnId} txnId={txnId} onBusy={setBusy} risk={risk} onRisk={onRisk} />
    </>
  );
}
