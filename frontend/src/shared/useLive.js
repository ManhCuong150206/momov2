import { useEffect, useRef } from "react";
import { on } from "./live.js";

/** Gọi `handler(type, data)` khi có một trong các sự kiện `types` (xem live.js). */
export function useLive(types, handler) {
  const ref = useRef(handler);
  ref.current = handler;
  const key = types.join(",");
  useEffect(() => {
    const offs = key.split(",").map((type) => on(type, (data) => ref.current(type, data)));
    return () => offs.forEach((off) => off());
  }, [key]);
}
