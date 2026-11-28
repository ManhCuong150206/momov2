import React, { useEffect, useState } from "react";
import { api } from "../../shared/api.js";
import { useLive } from "../../shared/useLive.js";

export default function ReturnCaseNotice({ txnId, onOpenChat, busy }) {
  const [record, setRecord] = useState(null);
  const [failed, setFailed] = useState(false);
  const [revision, refresh] = useState(0);
  useLive(["case_changed", "resync"], () => refresh(n => n + 1));
  useEffect(() => {
    const controller = new AbortController();
    api.get(`/cases/return-context/${txnId}`, { signal: controller.signal })
      .then(data => {
        if (!controller.signal.aborted) { setRecord(data.case); setFailed(false); }
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [txnId, revision]);
  if (failed) return <p role="status">Chưa tải được trạng thái hồ sơ. <button type="button" className="link" onClick={() => refresh(n => n + 1)}>Thử lại</button></p>;
  if (!record) return null;
  const label = record.status === "done"
    ? (record.decision === "dangerous" ? "Nhân viên đã xác nhận có dấu hiệu nguy hiểm." : "Hồ sơ đã có kết luận. Hãy xem lại trước khi hoàn.")
    : (record.status === "new" ? "Hồ sơ đang chờ nhân viên xác minh." : "Nhân viên đang xác minh giao dịch này.");
  return <aside className="return-context small" aria-label="Hồ sơ của giao dịch">
    <strong>Hồ sơ #{record.id}</strong><p role="status">{label}</p>
    <button type="button" className="secondary" disabled={busy} onClick={() => onOpenChat(txnId)}>Xem hồ sơ #{record.id}</button>
  </aside>;
}
