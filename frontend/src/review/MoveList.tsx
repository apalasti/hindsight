import { Fragment, useLayoutEffect, useRef } from "react";
import type { Review } from "@/api/types";
import { lineTokens, moveRows } from "@/lib/format";
import type { Line } from "./state";

const cell =
  "flex h-[27px] items-center pr-2 pl-2.5 font-medium hover:bg-panel-2 hover:text-strong";

export function MoveList({
  moves,
  result,
  current,
  line,
  lineStep,
  onSelect,
  onSelectLine,
}: {
  moves: Review["game"]["moves"];
  result: Review["game"]["result"];
  current: number | null;
  line: Line | null;
  lineStep: number | null;
  onSelect(ply: number): void;
  onSelectLine(step: number): void;
}) {
  const list = useRef<HTMLDivElement>(null);

  const targetSelector =
    lineStep !== null
      ? `[data-step="${lineStep}"]`
      : current !== null
        ? `[data-ply="${current}"]`
        : null;

  useLayoutEffect(() => {
    const box = list.current;
    const target = targetSelector
      ? box?.querySelector<HTMLElement>(targetSelector)
      : null;
    if (!box || !target) return;
    const outer = box.getBoundingClientRect();
    const inner = target.getBoundingClientRect();
    if (inner.top >= outer.top && inner.bottom <= outer.bottom) return;
    box.scrollTop += inner.top - outer.top - (outer.height - inner.height) / 2;
  }, [targetSelector]);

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

  const lineBlock = line && (
    <div className="ml-[38px] border-l-2 border-line-2 bg-sunk py-[6px] pr-[10px] pb-[7px] pl-[14px] text-[13px] leading-[1.7] text-faint">
      (
      {lineTokens(line.from, line.sans).map((token, i) => (
        <span key={token.step}>
          {token.number && (
            <span
              className={`text-[12px] text-faint ${i === 0 ? "mr-px" : "mx-px ml-1"}`}
            >
              {token.number}
            </span>
          )}
          <button
            type="button"
            data-step={token.step}
            onClick={() => onSelectLine(token.step)}
            className={`cursor-pointer rounded-[3px] px-[3px] py-px hover:bg-panel-2 hover:text-strong ${lineStep === token.step ? "bg-accent-bg font-semibold text-strong" : "text-foreground"}`}
          >
            {token.san}
          </button>
        </span>
      ))}
      )
    </div>
  );
  const lineAfterRow =
    line && line.from >= 1 ? Math.floor((line.from - 1) / 2) + 1 : null;

  return (
    <div
      ref={list}
      className="min-h-0 flex-1 overflow-y-auto rounded-md bg-panel py-0.5"
    >
      {line?.from === 0 && lineBlock}
      {moveRows(moves).map((row) => (
        <Fragment key={row.number}>
          <div className="grid grid-cols-[38px_1fr_1fr]">
            <div className="flex h-[27px] items-center justify-center bg-sunk text-[12px] text-faint tabular-nums">
              {row.number}.
            </div>
            {game(row.number * 2 - 1, row.white)}
            {game(row.number * 2, row.black)}
          </div>
          {lineAfterRow === row.number && lineBlock}
        </Fragment>
      ))}
      <div className="py-2 text-center text-[13px] font-semibold text-muted-foreground">
        {result}
      </div>
    </div>
  );
}
