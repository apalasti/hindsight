import { useEffect, type Dispatch } from "react";
import type { Action } from "./state";

type KeyEventLike = {
  key: string;
  target: EventTarget | null;
  metaKey: boolean;
  ctrlKey: boolean;
  altKey: boolean;
};

function isTyping(target: EventTarget | null): boolean {
  const el = target as { tagName?: string; isContentEditable?: boolean } | null;
  if (!el) return false;
  return (
    el.tagName === "INPUT" ||
    el.tagName === "TEXTAREA" ||
    el.tagName === "SELECT" ||
    el.isContentEditable === true
  );
}

const NAV: Record<string, "start" | "back" | "forward" | "end"> = {
  Home: "start",
  ArrowLeft: "back",
  ArrowRight: "forward",
  End: "end",
};

export function keyAction(e: KeyEventLike): Action | null {
  if (e.metaKey || e.ctrlKey || e.altKey || isTyping(e.target)) return null;
  if (e.key in NAV) return { type: "nav", to: NAV[e.key] };
  if (e.key === "f") return { type: "flip" };
  return null;
}

export function useReviewKeys(dispatch: Dispatch<Action>) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const action = keyAction(e);
      if (!action) return;
      if (action.type === "nav") e.preventDefault();
      dispatch(action);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [dispatch]);
}
