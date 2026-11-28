import { useState } from "react";
import { useLive } from "../../shared/useLive.js";

/**
 * Danh sách thông báo của người dùng, mới nhất trước. Không gọi API định kỳ:
 * kết nối SSE dùng chung gửi lịch sử khi mở kết nối và gửi thông báo mới khi có (xem shared/live.js).
 */
export function useNotifications(onNew) {
  const [items, setItems] = useState([]);
  useLive(["notification", "reset"], (type, n) => {
    if (type === "reset") { setItems([]); return; }
    setItems((cur) => (cur.some((x) => x.id === n.id) ? cur : [n, ...cur].sort((a, b) => b.id - a.id)));
    onNew && onNew(n);
  });
  return items;
}
