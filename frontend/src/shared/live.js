/**
 * Kênh sự kiện thời gian thực dùng chung cho cả app: MỘT kết nối SSE mỗi tab, server chỉ gửi khi có thao tác.
 *
 * - Không gọi API định kỳ. Trang chỉ tải dữ liệu khi mở, khi người dùng thao tác, hoặc khi nhận sự kiện.
 * - Tab bị ẩn: đóng kết nối. Quay lại: phát "resync" để trang tải lại một lần, rồi mở lại kết nối.
 * - SSE hỏng liên tiếp (proxy chặn): chuyển sang hỏi thưa 15 giây/lần, chỉ khi tab đang hiện.
 *
 * Sự kiện: notification, txn_incoming, wallet_changed, case_changed, queue_changed, reset, resync.
 */
import { api, session } from "./api.js";

const POLL_MS = 15000;
const MAX_SSE_FAILURES = 3;
const EVENTS = ["notification", "txn_incoming", "wallet_changed", "case_changed", "queue_changed", "dye_changed", "dye_received", "reset", "ready"];

const listeners = new Map();
let es = null;
let pollTimer = null;
let retryTimer = null;
let failures = 0;
let lastNotification = 0;
let started = false;

function emit(type, data) {
  for (const fn of listeners.get(type) || []) {
    try { fn(data); } catch (err) { console.error(err); }
  }
}

function onNotification(n) {
  if (!n || n.id <= lastNotification) return;
  lastNotification = n.id;
  emit("notification", n);
}

function closeAll() {
  if (es) { es.close(); es = null; }
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  if (retryTimer) { clearTimeout(retryTimer); retryTimer = null; }
}

async function pollOnce() {
  if (document.hidden || !session.get()) return;
  try {
    (await api.get(`/events/poll?since=${lastNotification}`)).forEach(onNotification);
    emit("resync");
  } catch { /* lần sau thử lại */ }
}

function startPolling() {
  if (pollTimer) return;
  pollOnce();
  pollTimer = setInterval(pollOnce, POLL_MS);
}

function connect() {
  const s = session.get();
  if (!s || document.hidden || es || pollTimer) return;
  if (typeof EventSource === "undefined" || failures >= MAX_SSE_FAILURES) { startPolling(); return; }
  es = new EventSource(`/events/stream?since=${lastNotification}&token=${encodeURIComponent(s.access_token)}`);
  es.addEventListener("notification", (e) => onNotification(JSON.parse(e.data)));
  for (const type of EVENTS.filter((t) => t !== "notification")) {
    es.addEventListener(type, (e) => {
      if (type === "ready") failures = 0;
      if (type === "reset") lastNotification = 0;  // DB demo được tạo lại: id thông báo đếm lại từ 1
      emit(type, e.data ? JSON.parse(e.data) : {});
    });
  }
  es.onerror = () => {
    // Đóng hẳn (không để trình duyệt tự kết nối lại liên tục), thử lại có giãn cách
    closeAll();
    failures += 1;
    if (failures >= MAX_SSE_FAILURES) startPolling();
    else retryTimer = setTimeout(connect, 2000 * failures);
  };
}

function onVisibility() {
  if (document.hidden) { closeAll(); return; }
  emit("resync");
  connect();
}

function start() {
  if (started) return;
  started = true;
  document.addEventListener("visibilitychange", onVisibility);
  connect();
}

function stop() {
  started = false;
  document.removeEventListener("visibilitychange", onVisibility);
  closeAll();
}

/** Đăng ký nhận một loại sự kiện. Trả hàm hủy. Kết nối mở khi có người nghe đầu tiên, đóng khi không còn ai. */
export function on(type, fn) {
  if (!listeners.has(type)) listeners.set(type, new Set());
  listeners.get(type).add(fn);
  start();
  return () => {
    listeners.get(type)?.delete(fn);
    if ([...listeners.values()].every((set) => set.size === 0)) stop();
  };
}

/** Gọi khi đăng xuất: đóng kết nối và quên trạng thái. */
export function resetLive() {
  stop();
  listeners.clear();
  failures = 0;
  lastNotification = 0;
}
