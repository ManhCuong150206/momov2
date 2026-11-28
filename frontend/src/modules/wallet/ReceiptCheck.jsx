import React, { useState } from "react";
import { FileSearch } from "lucide-react";
import { api, fmtTime, parseVnd, vnd } from "../../shared/api.js";

const RESULT_LABEL = {
  matched: "Sổ ví đã ghi nhận khoản tiền",
  amount_mismatch: "Số tiền trên biên lai khác sổ ví",
  not_found: "Chưa thấy mã này trong các khoản tiền đến",
};

export default function ReceiptCheck() {
  const [code, setCode] = useState("");
  const [amount, setAmount] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function check(e) {
    e.preventDefault();
    if (busy) return;
    setError("");
    setResult(null);
    const reference = code.trim().replace(/^#/, "");
    const txnId = Number(reference);
    const value = parseVnd(amount);
    if (!/^\d+$/.test(reference) || !Number.isSafeInteger(txnId) || txnId < 1 || value === null) {
      setError("Nhập mã giao dịch ví và số tiền hợp lệ. Ví dụ: #123 và 200.000.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.post("/wallet/receipts/check", { txn_id: txnId, amount: value }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const ledger = result?.transaction;
  return (
    <section className="card receipt-card" aria-labelledby="receipt-title">
      <div className="section-heading">
        <span className="tile"><FileSearch size={21} /></span>
        <div><h2 id="receipt-title">Đối chiếu biên lai</h2><p className="muted">Nhập mã và số tiền ghi trên biên lai để xem ví đã nhận chưa. Khi dùng thử, bạn có thể lấy mã bắt đầu bằng # ở mục Lịch sử giao dịch.</p></div>
      </div>
      <form className="transfer-submit" onSubmit={check} onChange={() => { setResult(null); setError(""); }}>
        <div className="receipt-fields">
          <div><label htmlFor="receipt-code">Mã giao dịch ví</label><input id="receipt-code" inputMode="numeric" maxLength={17} value={code} onChange={(e) => setCode(e.target.value)} disabled={busy} required /></div>
          <div><label htmlFor="receipt-amount">Số tiền trên biên lai (đ)</label><input id="receipt-amount" inputMode="numeric" maxLength={20} value={amount} onChange={(e) => setAmount(e.target.value)} disabled={busy} required /></div>
          <button disabled={busy} className="secondary">{busy ? "Đang đối chiếu…" : "Đối chiếu"}</button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {result && <div className={`receipt-result ${result.status === "matched" ? "receipt-matched" : ""}`} role="status">
          <strong>{RESULT_LABEL[result.status]}</strong>
          {ledger && <div>#{ledger.id} · <strong>{vnd(ledger.amount)}</strong> từ {ledger.counterparty_name} ({ledger.counterparty_phone}) · {fmtTime(ledger.created_at)}</div>}
          <p className="small">{result.status === "matched" ? "Kết quả xác nhận bản ghi trong ví. Ảnh biên lai vẫn có thể đã bị chỉnh sửa." : "Hãy kiểm tra lại mã và số tiền trong ví trước khi giao hàng hoặc hoàn tiền."}</p>
        </div>}
      </form>
    </section>
  );
}
