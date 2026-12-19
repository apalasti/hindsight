import { useLayoutEffect, useRef } from "react";
import type { Review } from "@/api/types";
import { moveRows } from "@/lib/format";

const cell =
  "flex h-[27px] items-center pr-2 pl-2.5 font-medium hover:bg-panel-2 hover:text-strong";

export function MoveList({
  moves,
  result,
  current,
  onSelect,
}: {
  moves: Review["game"]["moves"];
  result: Review["game"]["result"];
  current: number | null;
  onSelect(ply: number): void;
}) {
  const list = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const box = list.current;
    const target = box?.querySelector<HTMLElement>(`[data-ply="${current}"]`);
    if (!box || !target) return;
    const outer = box.getBoundingClientRect();
    const inner = target.getBoundingClientRect();
    if (inner.top >= outer.top && inner.bottom <= outer.bottom) return;
    box.scrollTop += inner.top - outer.top - (outer.height - inner.height) / 2;
  }, [current]);

  const game = (ply: number, san: string | undefined) =>
    san === undefined ? (
      <div className={cell} />
    ) : (
      <button
        type="button"
        data-ply={ply}
        onClick={() => onSelect(ply)}
        className={`${cell} cursor-pointer text-left ${current === ply ? "bg-accent-bg font-semibold text-strong" : ""}`}
      >
        {san}
      </button>
    );

  return (
    <div
      ref={list}
      className="min-h-0 flex-1 overflow-y-auto rounded-md bg-panel py-0.5"
    >
      {moveRows(moves).map((row) => (
        <div key={row.number} className="grid grid-cols-[38px_1fr_1fr]">
          <div className="flex h-[27px] items-center justify-center bg-sunk text-[12px] text-faint tabular-nums">
            {row.number}.
          </div>
          {game(row.number * 2 - 1, row.white)}
          {game(row.number * 2, row.black)}
        </div>
      ))}
      <div className="py-2 text-center text-[13px] font-semibold text-muted-foreground">
        {result}
      </div>
    </div>
  );
}
