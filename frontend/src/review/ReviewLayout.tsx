import type { CSSProperties, ReactNode } from "react";

const LEFT = "clamp(220px, 17vw, 272px)";
const RIGHT = "clamp(340px, 27vw, 440px)";

const style = {
  "--board": `min(calc(100vh - 74px), calc(100vw - 92px - ${LEFT} - ${RIGHT}))`,
  gridTemplateColumns: `${LEFT} calc(var(--board) + 28px) ${RIGHT}`,
  height: "calc(var(--board) + 42px)",
} as CSSProperties;

export function ReviewLayout({
  left,
  board,
  right,
}: {
  left: ReactNode;
  board: ReactNode;
  right: ReactNode;
}) {
  return (
    <div className="grid h-screen place-content-center p-4">
      <div className="grid gap-4" style={style}>
        <div className="flex min-h-0 flex-col gap-2.5">{left}</div>
        <div className="flex min-h-0 flex-col gap-2.5">{board}</div>
        <div className="min-h-0">{right}</div>
      </div>
    </div>
  );
}
