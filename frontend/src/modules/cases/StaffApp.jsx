import React, { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { api, displayRiskScore, fmtTime, vnd, LEVEL_VI, STATUS_VI, COND_VI, IMG_LABEL_VI } from "../../shared/api.js";
import { useLive } from "../../shared/useLive.js";
import { RiskCard } from "../assistant/Chat.jsx";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock3, Inbox, ListFilter, ShieldAlert } from "lucide-react";
import { Empty, Layout } from "../../shared/Layout.jsx";
const AssignedRadar = lazy(() => import("../wallet/DyeLab.jsx").then(module => ({ default: module.AssignedRadar })));

const SHIFTS = [
  ["", "Tất cả ca"],
  ["morning", "Sáng 06-14"],
  ["afternoon", "Chiều 14-22"],
  ["night", "Đêm 22-06"],
];

function GraphView({ graph }) {
  const W = 340,
    H = 260,
    cx = W / 2,
    cy = H / 2;
  const nodes = graph.nodes;

  const pos = {};
  // Bố cục vòng tròn: người chuyển ở giữa, nạn nhân bên phải, các tài khoản liên quan ở vòng ngoài
  const others = nodes.filter((x) => x.role === "related");
  nodes.forEach((x) => {
    if (x.role === "sender") pos[x.id] = [cx - 60, cy];
    else if (x.role === "victim") pos[x.id] = [cx + 110, cy];
  });
  others.forEach((x, i) => {
    const a = (2 * Math.PI * i) / Math.max(others.length, 1) - Math.PI / 2;
    pos[x.id] = [cx - 40 + 100 * Math.cos(a), cy + 100 * Math.sin(a)];
  });
  const color = (x) =>
    x.role === "victim" ? "var(--graph-victim)" : x.role === "sender" ? "var(--danger-text)" : graph.suggested_group.includes(x.id) ? "var(--warning-text)" : "var(--muted)";
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="graph" role="img" aria-label="Đồ thị liên kết tài khoản">
        {graph.edges.map((e, i) => {
          const a = pos[e.source],
            b = pos[e.target];
          if (!a || !b) return null;
          const dev = e.kinds.includes("device");
          return (
            <line key={i} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={dev ? "var(--warning-text)" : "var(--muted)"} strokeWidth={dev ? 2 : 1.5} strokeDasharray={dev ? "5 3" : ""} />
          );
        })}
        {nodes.map((x) => (
          <g key={x.id} transform={`translate(${pos[x.id][0]},${pos[x.id][1]})`}>
            <circle r="14" fill={color(x)} />
            <text y="28" textAnchor="middle" fontSize="9">
              {x.phone.slice(-4).padStart(x.phone.length, "•").slice(-7)}
            </text>
          </g>
        ))}
      </svg>
      <div className="small muted">
        <span style={{ color: "var(--danger-text)" }}>●</span> người chuyển · <span style={{ color: "var(--graph-victim)" }}>●</span> người dùng · <span style={{ color: "var(--warning-text)" }}>●</span> nghi đồng bọn ·
        đường nét đứt = thiết bị chung · đường liền = chuyển tiền
      </div>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng tài khoản liên quan"><table className="tbl small">
        <thead>
          <tr>
            <th>SĐT</th>
            <th>Vai trò</th>
            <th>Tạo cách đây</th>
            <th>Thiết bị</th>
            <th>Cụm</th>
          </tr>
        </thead>
        <tbody>
          {nodes.map((x) => (
            <tr key={x.id}>
              <td>{x.phone}</td>
              <td>{x.role === "sender" ? "Người chuyển" : x.role === "victim" ? "Người dùng" : graph.suggested_group.includes(x.id) ? "Nghi đồng bọn" : "Liên quan"}</td>
              <td>{x.created_days_ago} ngày</td>
              <td>{x.device_id}</td>
              <td>{x.suspicious_cluster ? "nghi ngờ" : x.cluster >= 0 ? x.cluster : "-"}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      <div className="small muted">{graph.note}</div>
    </div>
  );
}

function EvidenceImage({ caseId, ev }) {
  const [url, setUrl] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let u;
    let active = true;
    api.blobUrl(`/staff/cases/${caseId}/evidence/${ev.id}/file`)
      .then((x) => {
        if (!active) return URL.revokeObjectURL(x);
        u = x;
        setUrl(x);
      })
      .catch((err) => { if (active) setError(err.message); });
    return () => {
      active = false;
      if (u) URL.revokeObjectURL(u);
    };
  }, [caseId, ev.id]);
  if (error) return <p className="error" role="alert">{error}</p>;
  return url ? <img src={url} className="evimg" alt="bằng chứng" /> : <div className="muted">Đang tải ảnh…</div>;
}

function CaseDetail({ id, onBack }) {
  const [d, setD] = useState(null);
  const [graph, setGraph] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const x = await api.get(`/staff/cases/${id}`);
    setD(x);
    setGraph(await api.get(`/staff/cases/${id}/graph`));
  }, [id]);
  useEffect(() => {
    load().catch((e) => setErr(e.message));
  }, [load]);
  // Nhân viên khác vừa xử lý đúng ca đang mở: tải lại chi tiết
  useLive(["queue_changed"], (_, data) => { if (data?.case_id === id) load().catch((e) => setErr(e.message)); });

  async function decide(decision) {
    setErr("");
    setBusy(true);
    try {
      await api.post(`/staff/cases/${id}/decision`, { decision, message: decision === "dangerous" ? msg : "" });
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function sendMsg() {
    if (!msg.trim()) return;
    setErr("");
    setBusy(true);
    try {
      await api.post(`/staff/cases/${id}/message`, { text: msg });
      setMsg("");
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function exportCase(format) {
    setErr("");
    try {
      await api.download(`/staff/cases/${id}/export?format=${format}`, `case_${id}.${format}`);
    } catch (error) {
      setErr(error.message);
    }
  }

  if (err && !d) return <div className="card"><button className="link" onClick={onBack}><ArrowLeft size={16} /> Danh sách ca</button><p className="error" role="alert">{err}</p></div>;
  if (!d) return <div className="card muted"><button className="link" onClick={onBack}><ArrowLeft size={16} /> Danh sách ca</button> Đang tải…</div>;
  const done = d.status === "done";
  return (
    <div className="case-detail">
      <button className="link full" onClick={onBack}>
        <ArrowLeft size={16} /> Danh sách ca
      </button>
      <div className="card">
        <div className="row between">
          <b>
            Ca #{d.id} · {d.shift_label}
          </b>
          <span className={"tag " + d.risk_level}>{LEVEL_VI[d.risk_level]}</span>
        </div>
        <div className="small">
          {STATUS_VI[d.status]}
          {d.decision ? ` · kết luận: ${d.decision === "dangerous" ? "Nguy hiểm" : "Thấp"}` : ""}
        </div>
        <div>
          {vnd(d.transaction.amount)} từ <b>{d.sender.name}</b> ({d.sender.phone}) tới <b>{d.victim.name}</b>
        </div>
        <div className="small">Nội dung: “{d.transaction.note || "(trống)"}” · {fmtTime(d.transaction.created_at)}</div>
        <div className="small">
          Điều kiện người lạ ({d.transaction.stranger_score}/5):{" "}
          {Object.entries(d.transaction.stranger_conditions).filter(([, v]) => v).map(([k]) => COND_VI[k]).join(", ") || "không"}
        </div>
        {d.sender.flagged && <div className="error">Tài khoản người chuyển đã bị gắn cờ (không chuyển khoản đi được)</div>}
      </div>

      <div className="card"><h2>Điểm rủi ro và giải thích</h2>
        <RiskCard risk={d.explanation} />
        {d.model_top_terms.length > 0 && (
          <div className="small muted">
            Từ có hệ số dương lớn nhất của Logistic Regression: {d.model_top_terms.map((t) => `${t.term} (${t.coef})`).join(", ")}
          </div>
        )}
      </div>

      <div className="card"><h2>Bằng chứng</h2>
        {d.evidence.length === 0 && <div className="muted small">Người dùng chưa gửi tin nhắn hoặc ảnh.</div>}
        {d.evidence.map((e) =>
          e.type === "text" || e.type === "return_mismatch" ? (
            <div className="bubble user" key={e.id}>
              {e.type === "return_mismatch" && <strong>Đối chiếu người nhận<br /></strong>}
              {e.content}
            </div>
          ) : (
            <div key={e.id}>
              <EvidenceImage caseId={d.id} ev={e} />
              <div className="small">Loại ảnh (CNN): {IMG_LABEL_VI[e.cnn_label] || "-"}</div>
              <div className="small">Chữ OCR: {e.ocr_text || "(không đọc được)"}</div>
            </div>
          )
        )}
      </div>

      <div className="card">
        <h2>Tra cứu SĐT {d.phone.phone}</h2>
        <div>
          Danh sách đen nội bộ:{" "}
          {d.phone.blacklisted ? <b className="error">CÓ ({d.phone.blacklist.reason})</b> : "không có"}
        </div>
        <div className="small">
          Nhà mạng (giả lập): {d.phone.carrier.carrier} · đăng ký {d.phone.carrier.registered_days} ngày · {d.phone.carrier.reports} phản ánh
          {d.phone.carrier.agency_flag ? " · cơ quan chức năng đã gắn cờ" : ""}
          {d.phone.carrier.note ? ` · ${d.phone.carrier.note}` : ""}
        </div>
        <div className="small muted">Dữ liệu nhà mạng/cơ quan chức năng là mô phỏng.</div>
      </div>

      <div className="card full"><h2>Đồ thị liên kết tài khoản</h2>
        {graph ? <GraphView graph={graph} /> : <div className="muted">Đang tải…</div>}
      </div>

      <div className="card"><h2>Kết luận</h2>
        {err && <div className="error" role="alert">{err}</div>}
        <textarea aria-label="Tin nhắn hỗ trợ" rows={3} value={msg} placeholder="Tin nhắn hỗ trợ gửi cho người dùng (có thể để trống để dùng mẫu)" onChange={(e) => setMsg(e.target.value)} />
        <div className="row wrap">
          <button className="danger" disabled={done || busy} onClick={() => decide("dangerous")}>
            Nguy hiểm
          </button>
          <button className="ok-btn" disabled={done || busy} onClick={() => decide("low")}>
            Không nguy hiểm
          </button>
          <button className="secondary" disabled={busy || !msg.trim()} onClick={sendMsg}>
            Chỉ nhắn tin
          </button>
        </div>
        <div className="row wrap">
          <button className="secondary" onClick={() => exportCase("csv")}>
            Xuất CSV
          </button>
          <button className="secondary" onClick={() => exportCase("json")}>
            Xuất JSON
          </button>
        </div>
        <div className="small muted">“Nguy hiểm” sẽ gắn cờ tài khoản người chuyển và nhắn cho người dùng. Việc làm việc với người chuyển diễn ra ngoài hệ thống.</div>
      </div>

      <div className="card full"><h2>Nhật ký hành động</h2>
        {d.actions.map((a, i) => (
          <div className="small" key={i}>
            {fmtTime(a.created_at)} · {a.staff} · <b>{a.action}</b> {a.note}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function StaffApp({ me, onLogout }) {
  const [tab, setTab] = useState("cases");
  const [shift, setShift] = useState("");
  const [status, setStatus] = useState("");
  const [data, setData] = useState(null);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async (signal) => {
    const q = new URLSearchParams();
    if (shift) q.set("shift", shift);
    if (status) q.set("status", status);
    try {
      const result = await api.get(`/staff/cases?${q}`, { signal });
      if (signal?.aborted) return;
      setData(result);
      setError("");
    } catch (err) {
      if (!signal?.aborted) setError(err.message);
    }
  }, [shift, status]);

  useEffect(() => {
    if (tab !== "cases" || open) return;
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, [load, tab, open]);

  // Hàng đợi chỉ tải lại khi server báo có ca mới/đổi trạng thái hoặc khi quay lại tab
  useLive(["queue_changed", "resync"], () => { if (tab === "cases" && !open) load(); });
  useLive(["reset"], () => window.location.reload());

  const cases = data?.cases || [];
  const currentShift = SHIFTS.find(([id]) => id === data?.current_shift)?.[1] || "Đang tải…";
  const stats = [
    { label: "Ca trong bộ lọc", value: cases.length, icon: Inbox },
    { label: "Rủi ro cao", value: cases.filter((item) => item.risk_level === "high").length, icon: ShieldAlert },
    { label: "Đã xử lý xong", value: cases.filter((item) => item.status === "done").length, icon: CheckCircle2 },
  ];

  return (
    <Layout me={me} nav={[{ id: "cases", label: "Hàng đợi ca", icon: Inbox }, {id:"radar",label:"Radar dòng tiền",icon:ShieldAlert}]} active={tab} onNavigate={next => {setTab(next); setOpen(null);}} onLogout={onLogout} title={tab === "radar" ? "Radar dòng tiền" : open ? `Ca #${open}` : "Hàng đợi ca"} staff>
      {tab === "radar" ? <Suspense fallback={<p role="status">Đang tải Radar…</p>}>
        <AssignedRadar onOpenCase={id=>{setOpen(id); setTab("cases");}}/>
      </Suspense> : <>
      <div className="page-heading">
        <div><h1>{open ? `Chi tiết ca #${open}` : "Hàng đợi xử lý"}</h1><p className="muted">{open ? "Đối chiếu bằng chứng và kết luận ca." : "Theo dõi giao dịch cần xác minh theo ca trực."}</p></div>
        <span className="shift-pill"><Clock3 size={15} /> Ca trực hiện tại · {currentShift}</span>
      </div>
      {open ? <CaseDetail key={open} id={open} onBack={() => setOpen(null)} /> : <>
        <div className="card staff-metrics" aria-label="Thống kê trong bộ lọc">
          {stats.map(({ label, value, icon: Icon }) => <div className="metric" key={label}><span className="tile"><Icon size={19} /></span><div><strong>{data ? value : error ? "?" : "…"}</strong><span className="muted small">{label}</span></div></div>)}
        </div>
        <section className="card staff-list">
          <div className="section-heading"><span className="tile"><ListFilter size={20} /></span><div><h2>Danh sách ca</h2><p className="muted">Ưu tiên theo mức rủi ro và thời gian chờ.</p></div></div>
          <div className="filters">
            <div><label htmlFor="staff-shift">Ca trực</label><select id="staff-shift" value={shift} onChange={(e) => setShift(e.target.value)}>{SHIFTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div>
            <div><label htmlFor="staff-status">Trạng thái</label><select id="staff-status" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Mọi trạng thái</option>{Object.entries(STATUS_VI).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div>
          </div>
          {error && <p className="error" role="alert">{error} <button className="link" onClick={() => load()}>Thử lại</button></p>}
          {!data && !error && <p className="muted">Đang tải ca…</p>}
          {data && cases.length === 0 && <Empty icon={Inbox} title="Chưa có ca trong bộ lọc">Ca cần xác minh sẽ xuất hiện tại đây.</Empty>}
          {cases.length > 0 && <div className="table-scroll" tabIndex={0} role="region" aria-label="Danh sách ca">
            <table className="tbl cases-table" role="table">
              <thead role="rowgroup"><tr role="row"><th id="case-id" scope="col" role="columnheader">Ca và số tiền</th><th id="case-parties" scope="col" role="columnheader">Người dùng / Người gửi</th><th id="case-risk" scope="col" role="columnheader">Rủi ro</th><th id="case-shift" scope="col" role="columnheader">Ca trực</th><th id="case-status" scope="col" role="columnheader">Trạng thái</th><th id="case-action" scope="col" role="columnheader">Thao tác</th></tr></thead>
              <tbody role="rowgroup">{cases.map((item) => <tr key={item.id} role="row">
                <td role="cell" headers="case-id"><strong>#{item.id}</strong><div className="small">{vnd(item.amount)}</div></td>
                <td role="cell" headers="case-parties"><strong>{item.victim_name}</strong><div className="muted small">{item.sender_phone}</div></td>
                <td role="cell" headers="case-risk"><span className={`tag ${item.risk_level}`}>{LEVEL_VI[item.risk_level]} · {displayRiskScore(item.risk_score)}</span></td>
                <td role="cell" headers="case-shift">{item.shift_label}<div className="muted small">{item.assigned_staff ? "Đã gán" : "Chưa gán"}</div></td>
                <td role="cell" headers="case-status">{STATUS_VI[item.status]}<div className="muted small">Chờ {item.wait_minutes} phút</div></td>
                <td role="cell" headers="case-action"><button className="link" onClick={() => setOpen(item.id)} aria-label={`Xem ca #${item.id}`}>Xem ca <ArrowRight size={15} /></button></td>
              </tr>)}</tbody>
            </table>
          </div>}
        </section>
      </>}
      </>}
    </Layout>
  );
}
