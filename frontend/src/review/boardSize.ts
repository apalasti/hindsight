import { useState, useSyncExternalStore } from "react";
import type { PointerEvent } from "react";

export const BOARD_SIZE_KEY = "hindsight:board-size";
const MIN_BOARD = 400;

export type Layout = { left: number; right: number; max: number };

const clamp = (lo: number, x: number, hi: number) =>
  Math.min(hi, Math.max(lo, x));

export function layoutFor(vw: number, vh: number): Layout {
  const left = clamp(220, 0.17 * vw, 272);
  const right = clamp(340, 0.27 * vw, 440);
  const max = Math.floor(Math.min(vh - 74, vw - 92 - left - right));
  return { left, right, max };
}

export function fitBoard(user: number | null, vw: number, vh: number): number {
  const { max } = layoutFor(vw, vh);
  return Math.max(MIN_BOARD, Math.min(user ?? Infinity, max));
}

export function dragBoard(
  start: number,
  dx: number,
  dy: number,
  vw: number,
  vh: number,
): number {
  return fitBoard(Math.round(start + Math.max(dx, dy)), vw, vh);
}

export function parseSaved(raw: string | null): number | null {
  if (raw === null || raw.trim() === "") return null;
  const n = Number(raw);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function subscribe(onChange: () => void) {
  window.addEventListener("resize", onChange);
  return () => window.removeEventListener("resize", onChange);
}
const viewport = () => `${window.innerWidth}x${window.innerHeight}`;

export function useBoardSize() {
  const [vw, vh] = useSyncExternalStore(subscribe, viewport)
    .split("x")
    .map(Number);
  const [user, setUser] = useState(() =>
    parseSaved(localStorage.getItem(BOARD_SIZE_KEY)),
  );
  const layout = layoutFor(vw, vh);
  const size = fitBoard(user, vw, vh);

  const startDrag = (e: PointerEvent<HTMLElement>) => {
    const handle = e.currentTarget;
    handle.setPointerCapture(e.pointerId);
    const x0 = e.clientX;
    const y0 = e.clientY;
    const start = size;
    let last: number | null = null;
    const move = (m: globalThis.PointerEvent) => {
      last = dragBoard(
        start,
        m.clientX - x0,
        m.clientY - y0,
        window.innerWidth,
        window.innerHeight,
      );
      setUser(last);
    };
    const end = () => {
      if (last !== null) localStorage.setItem(BOARD_SIZE_KEY, String(last));
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", end);
      handle.removeEventListener("pointercancel", end);
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);
  };

  return { layout, size, startDrag };
}
