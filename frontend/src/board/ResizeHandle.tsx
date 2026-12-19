import type { PointerEvent } from "react";

const LABEL = "Drag to resize the board";

export function ResizeHandle({
  onResizeStart,
}: {
  onResizeStart(e: PointerEvent<HTMLElement>): void;
}) {
  return (
    <div
      title={LABEL}
      aria-label={LABEL}
      className="absolute -right-[13px] -bottom-[13px] z-10 size-[13px] cursor-nwse-resize touch-none opacity-45 transition-opacity duration-150 hover:opacity-100"
      onPointerDown={(e) => {
        e.preventDefault();
        onResizeStart(e);
      }}
    >
      <svg
        width="13"
        height="13"
        viewBox="0 0 13 13"
        stroke="#8d877e"
        strokeWidth="1.5"
        strokeLinecap="round"
      >
        <line x1="13" y1="4" x2="4" y2="13" />
        <line x1="13" y1="9" x2="9" y2="13" />
      </svg>
    </div>
  );
}
