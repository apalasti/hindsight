import type { CSSProperties, ReactNode } from "react";
import type { Layout } from "./boardSize";

export function ReviewLayout({
  size,
  layout,
  left,
  board,
  right,
}: {
  size: number;
  layout: Layout;
  left: ReactNode;
  board: ReactNode;
  right: ReactNode;
}) {
  const style = {
    "--board": `${size}px`,
    gridTemplateColumns: `${layout.left}px ${size + 28}px ${layout.right}px`,
    gridTemplateRows: `${size + 42}px`,
  } as CSSProperties;

  return (
    <div className="grid h-screen place-content-center p-4">
      <div className="grid gap-4" style={style}>
        <div className="flex min-h-0 flex-col gap-2.5">{left}</div>
        <div className="flex min-h-0 flex-col gap-2.5">{board}</div>
        <div className="flex min-h-0 flex-col overflow-hidden">{right}</div>
      </div>
    </div>
  );
}
