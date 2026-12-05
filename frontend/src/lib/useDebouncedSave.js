import { useCallback, useEffect, useRef } from "react";

// Debounced save that can be flushed (awaited) on Continue and is flushed automatically on unmount.
export const useDebouncedSave = (save, delay) => {
  const timer = useRef(null);
  const pending = useRef(null);
  const saveRef = useRef(save);
  saveRef.current = save;

  const flush = useCallback(async () => {
    clearTimeout(timer.current);
    timer.current = null;
    const payload = pending.current;
    pending.current = null;
    if (payload) await saveRef.current(payload);
  }, []);

  const schedule = useCallback((payload) => {
    pending.current = payload;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => flush().catch(() => {}), delay);
  }, [flush, delay]);

  const cancel = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = null;
    pending.current = null;
  }, []);

  useEffect(() => () => { flush().catch(() => {}); }, [flush]);

  return { schedule, flush, cancel };
};
