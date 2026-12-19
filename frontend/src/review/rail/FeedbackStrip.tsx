import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { sendFeedback } from "@/api/feedback";
import { ApiError } from "@/api/review";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { Anchor } from "../state";

export function FeedbackStrip({
  gameId,
  anchor,
}: {
  gameId: string;
  anchor: Anchor;
}) {
  const [text, setText] = useState("");
  const [saved, setSaved] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  const mutation = useMutation({
    mutationFn: (body: string) =>
      sendFeedback(gameId, { text: body, ...anchor }),
    onMutate: () => {
      clearTimeout(timer.current);
      setSaved(false);
    },
    onSuccess: () => {
      setText("");
      setSaved(true);
      timer.current = setTimeout(() => setSaved(false), 2000);
    },
  });

  const empty = text.trim() === "";
  const send = () => {
    if (!empty && !mutation.isPending) mutation.mutate(text);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      send();
    }
  };
  const error = mutation.error;

  return (
    <div className="shrink-0 border-t border-line px-3.5 py-2.5">
      <Textarea
        rows={2}
        aria-label="Feedback"
        placeholder="Feedback…"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
        className="text-text max-h-28 min-h-0 resize-none border-line-2 bg-sunk text-[13px] placeholder:text-faint"
      />
      <div className="mt-2 flex items-center justify-between gap-2">
        <div className="min-w-0 text-[13px]" role="status">
          {saved && <span className="text-muted-foreground">Saved</span>}
          {error && (
            <span className="text-mistake">
              Not saved:{" "}
              {error instanceof ApiError ? error.detail : error.message}
            </span>
          )}
        </div>
        <Button
          variant="outline"
          disabled={empty || mutation.isPending}
          onClick={send}
          className="h-auto border-line-2 bg-panel-2 px-3 py-1.5 text-[13px] hover:bg-[#34312d] hover:text-strong"
        >
          Send
        </Button>
      </div>
    </div>
  );
}
