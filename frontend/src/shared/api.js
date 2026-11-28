const KEY = "scamshield_session";

export const session = {
  get() {
    try {
      const current = sessionStorage.getItem(KEY);
      if (current) return JSON.parse(current);
      const legacy = localStorage.getItem(KEY);
      if (legacy) {
        sessionStorage.setItem(KEY, legacy);
        localStorage.removeItem(KEY);
      }
      return JSON.parse(legacy);
    } catch {
      return null;
    }
  },
  set(v) {
    sessionStorage.setItem(KEY, JSON.stringify(v));
  },
  clear() {
    sessionStorage.removeItem(KEY);
  },
};

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function errText(body, status) {
  const d = body && body.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return "Dữ liệu không hợp lệ";
  return `Lỗi ${status}`;
}

async function request(path, opts = {}) {
  const s = session.get();
  const headers = { ...(opts.headers || {}) };
  if (s) headers.Authorization = `Bearer ${s.access_token}`;
  if (opts.json) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.json);
  }
  const res = await fetch(path, { ...opts, headers });
  if (res.status === 401 && s && !path.startsWith("/auth")) {
    session.clear();
    window.location.reload();
  }
  if (!res.ok) {
    let body = null;
    try {
      body = await res.json();
    } catch {}
    throw new ApiError(res.status, errText(body, res.status));
  }
  return res;
}

export const api = {
  async get(path, opts) {
    return (await request(path, opts)).json();
  },
  async post(path, json) {
    return (await request(path, { method: "POST", json })).json();
  },
  async blobUrl(path) {
    const blob = await (await request(path)).blob();
    return URL.createObjectURL(blob);
  },
  async download(path, filename) {
    const blob = await (await request(path)).blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
  },
  /** Gọi chatbot, nhận SSE qua fetch. handlers: {risk, token, done} */
  async chat({ message, txnId, consent, file }, handlers) {
    const fd = new FormData();
    fd.append("message", message || "");
    fd.append("txn_id", txnId);
    fd.append("consent", consent ? "true" : "false");
    if (file) fd.append("image", file);
    const res = await request("/assistant/chat", { method: "POST", body: fd });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const block = buf.slice(0, i);
        buf = buf.slice(i + 2);
        let ev = "message";
        let data = "";
        for (const line of block.split("\n")) {
          if (line.startsWith("event: ")) ev = line.slice(7);
          else if (line.startsWith("data: ")) data += line.slice(6);
        }
        if (data && handlers[ev]) handlers[ev](JSON.parse(data));
      }
    }
  },
};

export const vnd = (n) => new Intl.NumberFormat("vi-VN").format(n) + "đ";
export function parseVnd(input) {
  const text = input.trim();
  if (!/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(text)) return null;
  const amount = Number(text.replace(/\./g, ""));
  return amount >= 1 && amount <= 1_000_000_000 ? amount : null;
}
export const fmtTime = (iso) => new Date(iso).toLocaleString("vi-VN");
export function displayRiskScore(score) {
  const bounded = Math.max(0, Math.min(100, score));
  const lower = Math.floor(bounded);
  // Match Python's zero-decimal formatting at the midpoint.
  return bounded - lower === 0.5 ? lower + (lower % 2) : Math.round(bounded);
}
export const LEVEL_VI = { low: "Thấp", medium: "Trung bình", high: "Cao" };
export const STATUS_VI = { new: "Mới", in_progress: "Đang xử lý", done: "Đã xong" };
export const COND_VI = {
  first_time: "Lần đầu chuyển cho bạn",
  not_friend: "Chưa kết bạn",
  not_in_contacts: "Không có trong danh bạ",
  new_account: "Tài khoản mới tạo",
  no_prior_contact: "Chưa từng liên hệ",
};
export const IMG_LABEL_VI = {
  threat: "Tin đe dọa/đòi nợ",
  wrong: 'Tin "chuyển nhầm"',
  fake_receipt: "Biên lai nghi giả",
  normal: "Ảnh bình thường",
};
