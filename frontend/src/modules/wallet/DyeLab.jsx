import React, { useEffect, useRef, useState } from "react";
import { api, parseVnd, vnd } from "../../shared/api.js";
import { useLive } from "../../shared/useLive.js";

const phases = { ready: "Chưa chuyển", paid: "Đã thanh toán", active: "Đang theo dấu",
  review: "Đang chờ xác minh", blocked: "Đã chặn", recovered: "Đã hoàn tiền", released: "Đã thanh quyết toán" };
const inputs = { unknown_call: "Cuộc gọi từ số lạ", sharing: "Đang chia sẻ màn hình",
  accessibility: "Đang bật dịch vụ trợ năng", pasted: "Đã dán số tài khoản",
  new_receiver: "Ví nhận mở dưới 14 ngày", shared_device: "Ít nhất 3 ví dùng chung thiết bị" };
const defaults = { unknown_call: true, sharing: true, accessibility: false, pasted: false, new_receiver: false, shared_device: false, guardian: true };

function FlowMap({ state }) {
  const peers = Object.keys(state.wallets);
  const nodes = { A: [24, 96], B: [96, 96], ...Object.fromEntries(peers.slice(1).map((k, i) => [k, [215, 18 + 39 * i]])) };
  return <svg viewBox="0 0 245 195" role="img" aria-label="Bản đồ hướng chuyển tiền từ A qua các ví trung gian">
    <defs><marker id="dye-arrow" markerWidth="5" markerHeight="5" refX="4" refY="2.5" orient="auto"><path d="M0 0L5 2.5L0 5Z" fill="currentColor"/></marker></defs>
    {state.edges.map((e, i) => {
      const [x, y] = nodes[e.from], [u, v] = nodes[e.to];
      const length = Math.hypot(u-x,v-y);
      return <line key={i} x1={x} y1={y} x2={u-15*(u-x)/length} y2={v-15*(v-y)/length}
        stroke="currentColor" strokeWidth="1.6" markerEnd="url(#dye-arrow)"><title>{e.from} → {e.to}: {vnd(e.amount)}</title></line>;
    })}
    {Object.entries(nodes).map(([key,[x,y]]) => <g key={key}>
      <circle cx={x} cy={y} r="12" fill="var(--surface)" stroke={state.locked.includes(key) ? "var(--danger-text)" : "currentColor"}/>
      <text x={x} y={y+4} textAnchor="middle" fill="currentColor" fontSize="12">{key}</text></g>)}
  </svg>;
}

export default function DyeLab() {
  const [s, set] = useState(null), [error, setError] = useState("");
  const [flags, setFlags] = useState(defaults), [amount, setAmount] = useState("3.000.000");
  const [note, setNote] = useState("Phí hồ sơ"), [src, source] = useState("B"), [dst, target] = useState("C");
  const [value, setValue] = useState("100.000"), [gate, gateway] = useState("ATM");
  const sending = useRef(false), [busy, setBusy] = useState(false);
  function sync(next) {
    set(previous => previous && previous.version > next.version ? previous : next);
  }
  async function load() {
    try { sync(await api.get("/demo/dye")); setError(""); } catch (e) { setError(e.message); }
  }
  useLive(["dye_changed", "ready", "resync"], (_, data) => {
    if (!data?.version || !s || data.version > s.version) load();
  });
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (s?.phase !== "active") return;
    const timer = setTimeout(load, Math.max(0, Date.parse(s.expires) - Date.now()) + 300);
    return () => clearTimeout(timer);
  }, [s?.expires, s?.phase]);
  async function act(action, extra = {}) {
    if (!s || sending.current) return;
    if ("amount" in extra && !(extra.amount > 0 && extra.amount <= 5000000)) {
      setError("Nhập số tiền từ 1đ đến 5.000.000đ."); return;
    }
    sending.current = true; setBusy(true); setError("");
    try { sync(await api.post("/demo/dye", { action, version: s.version, ...extra })); }
    catch (e) { await load(); setError(e.message); }
    finally { sending.current = false; setBusy(false); }
  }
  if (!s) return <p role="status">{error || "Đang tải sổ cái mô phỏng…"} {error && <button onClick={load}>Thử lại</button>}</p>;
  const active = s.phase === "active", ready = s.phase === "ready";
  const peers = Object.keys(s.wallets);
  const funded = peers.filter(k => s.wallets[k].clean + s.wallets[k].shadow > 0);
  const from = funded.includes(src) ? src : funded[0];
  const destinations = peers.filter(k => k !== from);
  const to = destinations.includes(dst) ? dst : destinations[0];
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(s, null, 2)], {type:"application/json"}));
    const a = document.createElement("a"); a.href = url; a.download = "scamshield-dong-tien.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <><p role="status"><strong>{phases[s.phase]}</strong>{s.score != null && ` · Điểm mô phỏng ${s.score}/100`}</p>
    {error && <p role="alert" className="error">{error}</p>}
    <div className="dye-grid">
      <section className="card"><h2>Ví người gửi A</h2><p>Số dư <strong>{vnd(s.balance)}</strong></p>
        {ready ? <fieldset disabled={busy}><legend>Thử chuyển tiền</legend>
          <p>{flags.unknown_call && flags.sharing ? "A đang nghe cuộc gọi lạ và chia sẻ màn hình. " : ""}Bấm Chuyển cho B để xem ví xử lý khoản tiền này như thế nào.</p>
          <details><summary>Thay đổi tình huống mẫu</summary>
          {Object.entries(inputs).map(([k,label]) => <label key={k}><input type="checkbox" checked={flags[k]} onChange={e => setFlags({...flags,[k]:e.target.checked})}/> {label}</label>)}
          <label><input type="checkbox" checked={flags.guardian} onChange={e => setFlags({...flags,guardian:e.target.checked})}/> Đã đăng ký người giám hộ mô phỏng</label>
          </details>
          <label>Số tiền gửi<input value={amount} inputMode="numeric" onChange={e=>setAmount(e.target.value)}/></label>
          <label>Nội dung giao dịch<input value={note} maxLength={100} onChange={e=>setNote(e.target.value)}/></label>
          <button onClick={()=>act("start",{...flags,amount:parseVnd(amount),note})}>Chuyển cho B</button>
        </fieldset> : <p>{s.phase === "blocked" ? "Lệnh chuyển đã bị chặn trước khi trừ tiền." : "Đã ghi nhận giao dịch chuyển cho B."}</p>}
        {s.transfer_note && <p>Nội dung: {s.transfer_note}</p>}
        {active && <button disabled={busy} onClick={()=>act("report")}>Tôi bị ép chuyển tiền</button>}
        {s.phase === "review" && <p>Tiền gốc đang được giữ. Bạn có thể kết thúc cuộc gọi và liên hệ hỗ trợ qua ứng dụng.</p>}
        {s.phase === "recovered" && s.settlement && <p>Đã hoàn vào ví A: <strong>{vnd(s.settlement.amount)}</strong></p>}
      </section>
      <section className="card"><h2>Ví nhận và trung gian</h2>
        <table><thead><tr><th>Ví</th><th>Số dư hiển thị</th></tr></thead><tbody>{peers.map(k=><tr key={k}><td>{k}{s.locked.includes(k) && " · khóa"}</td><td>{vnd(s.wallets[k].clean+s.wallets[k].shadow)}</td></tr>)}</tbody></table>
        {active && <fieldset disabled={busy}><legend>Luân chuyển trong ví</legend>
          {s.wallets.B.clean + s.wallets.B.shadow >= 5 && <button onClick={()=>act("split")}>Chia từ B sang 5 ví</button>}
          {from && <p role="status">Ví {from} đang có {vnd(s.wallets[from].clean+s.wallets[from].shadow)}. Bạn có thể thử rút qua ATM hoặc chuyển tiếp sang ví khác.</p>}
          <label>Ví nguồn<select value={from} onChange={e=>source(e.target.value)}>{funded.map(k=><option key={k}>{k}</option>)}</select></label>
          <label>Ví đích<select value={to} onChange={e=>target(e.target.value)}>{destinations.map(k=><option key={k}>{k}</option>)}</select></label>
          <label>Số tiền thao tác<input value={value} inputMode="numeric" onChange={e=>setValue(e.target.value)}/></label>
          <button className="secondary" onClick={()=>act("move",{source:from,target:to,amount:parseVnd(value)})}>Chuyển tiếp</button>
          <label>Nơi rút hoặc thanh toán<select value={gate} onChange={e=>gateway(e.target.value)}>{["ATM","Ngân hàng ngoài ví","Cửa hàng"].map(k=><option key={k}>{k}</option>)}</select></label>
          <button onClick={()=>act("exit",{source:from,gateway:gate,amount:parseVnd(value)})}>Thử thanh toán ra ngoài</button>
        </fieldset>}
      </section>
      <section className="card"><h2>Radar dòng tiền</h2><p>Tiền gốc đang được giữ <strong>{vnd(s.escrow)}</strong></p>
        {s.taint_id && <div className="small">Mã theo dấu · <code>{s.taint_id}</code></div>}
        {s.guardian_alert && <p>Đã tạo cảnh báo giám hộ trong mô phỏng.</p>}
        <FlowMap state={s}/>
        {s.phase !== "ready" && <details open><summary>Phần tiền được theo dấu trong mỗi ví</summary><table><thead><tr><th>Ví</th><th>Tiền thường</th><th>Tiền đánh dấu</th><th>Tỷ lệ</th></tr></thead><tbody>
          {Object.entries(s.wallets).map(([k,w])=><tr key={k}><td>{k}</td><td>{vnd(w.clean)}</td><td>{vnd(w.shadow)}</td><td>{Math.round(100*w.shadow/(w.clean+w.shadow || 1))}%</td></tr>)}</tbody></table></details>}
        {s.signals.length>0 && <details><summary>Giải thích điểm</summary>{s.signals.map(([label,weight])=><p key={label}>{label} · +{weight}</p>)}</details>}
        {s.edges.length>0 && <details><summary>Lịch sử các bước chuyển</summary><ol>{s.edges.map((e,i)=><li key={i}>{e.from} → {e.to}: {vnd(e.amount)}, đánh dấu {vnd(e.marked)}</li>)}</ol></details>}
        {s.events.map((e,i)=><p key={i}>{e}</p>)}
        {active && <div className="dye-actions"><button className="secondary" disabled={busy} onClick={()=>act("release")}>Tua 24 giờ</button></div>}
        {s.phase === "review" && <fieldset disabled={busy}><legend>Kết quả xác minh giả lập</legend>
          <button onClick={()=>act("recover")}>Xác nhận lừa đảo và hoàn tiền</button>
          <button className="secondary" onClick={()=>act("verify")}>Xác nhận giao dịch hợp lệ</button>
        </fieldset>}
        {!ready && <div className="dye-actions"><button className="secondary" onClick={download}>Xuất bản đồ JSON</button><button className="link" disabled={busy} onClick={()=>act("reset")}>Bắt đầu phiên mới</button></div>}
      </section>
    </div></>;
}
