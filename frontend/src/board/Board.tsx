import { Chessground } from "@lichess-org/chessground";
import type { Api } from "@lichess-org/chessground/api";
import type { Key } from "@lichess-org/chessground/types";
import "@lichess-org/chessground/assets/chessground.base.css";
import "@lichess-org/chessground/assets/chessground.brown.css";
import "@lichess-org/chessground/assets/chessground.cburnett.css";
import { useEffect, useMemo, useRef, type PointerEvent } from "react";
import { legalDests, type Color, type Position } from "@/chess/position";
import "./board.css";
import { MarkLayer } from "./MarkLayer";
import { ResizeHandle } from "./ResizeHandle";
import { NO_MARKS, type Marks } from "./marks";

export function Board({
  position,
  orientation,
  marks = NO_MARKS,
  onMove,
  onResizeStart,
}: {
  position: Position;
  orientation: Color;
  marks?: Marks;
  onMove?(from: Key, to: Key): void;
  onResizeStart?(e: PointerEvent<HTMLElement>): void;
}) {
  const element = useRef<HTMLDivElement>(null);
  const api = useRef<Api | null>(null);
  const moveHandler = useRef(onMove);
  useEffect(() => {
    moveHandler.current = onMove;
  });
  const movable = onMove !== undefined;
  const dests = useMemo(() => legalDests(position.fen), [position.fen]);

  useEffect(() => {
    const cg = Chessground(element.current!, {
      coordinates: true,
      animation: { duration: 200 },
      highlight: { lastMove: true, check: true },
      premovable: { enabled: false },
      drawable: { enabled: false, visible: false },
      movable: { free: false, showDests: true, color: undefined },
    });
    api.current = cg;
    return () => {
      cg.destroy();
      api.current = null;
    };
  }, []);

  useEffect(() => {
    const custom = new Map<Key, string>(
      marks.squares.map((s) => [s.square, `mark-${s.kind}`]),
    );
    api.current?.set({
      fen: position.fen,
      lastMove: position.lastMove ?? undefined,
      check: position.check,
      turnColor: position.turn,
      orientation,
      highlight: { lastMove: true, check: true, custom },
      movable: movable
        ? {
            free: false,
            showDests: true,
            color: position.turn,
            dests,
            events: { after: (from, to) => moveHandler.current?.(from, to) },
          }
        : { color: undefined, dests: new Map() },
    });
  }, [position, orientation, movable, dests, marks.squares]);

  return (
    <div className="relative aspect-square w-(--board) shadow-[0_2px_14px_rgba(0,0,0,.45)]">
      <div ref={element} className="size-full" />
      <MarkLayer arrows={marks.arrows} orientation={orientation} />
      {onResizeStart && <ResizeHandle onResizeStart={onResizeStart} />}
    </div>
  );
}
