import type { Kind } from "@/api/types";

export const KIND: Record<
  Kind,
  { glyph: string; label: string; dot: string; icon: string }
> = {
  miss: {
    glyph: "?!",
    label: "Analysis: you missed",
    dot: "bg-miss",
    icon: "bg-miss text-background",
  },
  blunder: {
    glyph: "??",
    label: "Analysis: your blunder",
    dot: "bg-mistake",
    icon: "bg-mistake text-background tracking-[-1px]",
  },
  mistake: {
    glyph: "?",
    label: "Analysis: your mistake",
    dot: "bg-mistake",
    icon: "ring-2 ring-inset ring-mistake text-mistake",
  },
  tricky: {
    glyph: "!?",
    label: "Analysis: tricky move",
    dot: "bg-good",
    icon: "bg-good text-background",
  },
};

export const EXPLAIN = { label: "Explanation", dot: "bg-explain" };
