import { useQuery } from "@tanstack/react-query";
import { ApiError, reviewQuery } from "@/api/review";
import { useMemo, useReducer, useState } from "react";
import type { Key } from "@lichess-org/chessground/types";
import type { Review as ReviewData } from "@/api/types";
import { Board } from "@/board/Board";
import { EvalBar } from "@/board/EvalBar";
import type { Marks } from "@/board/marks";
import { useStockfish } from "@/engine/useStockfish";
import { ghostMove } from "@/engine/uci";
import { StockfishBox } from "./StockfishBox";
import { Controls } from "./Controls";
import { useReviewKeys } from "./keys";
import {
  currentGamePly,
  currentLineStep,
  currentPosition,
  initReview,
  reviewReducer,
} from "./state";
import { legalDests } from "./positions";
import { GameInfo } from "./GameInfo";
import { MoveList } from "./MoveList";
import { ReviewLayout } from "./ReviewLayout";
import { useBoardSize } from "./boardSize";

export function ReviewPage({ id }: { id: string }) {
  const { data, error } = useQuery(reviewQuery(id));

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="grid h-screen place-items-center text-muted-foreground">
        No game {id}. Check the id in the URL.
      </div>
    );
  }
  if (error) {
    const detail = error instanceof ApiError ? error.detail : error.message;
    return (
      <div className="grid h-screen place-items-center p-4">
        <div
          role="alert"
          className="max-w-2xl rounded-md border-2 border-mistake bg-panel p-5"
        >
          <h1 className="mb-2 text-lg font-semibold text-strong">
            Cannot load game {id}
          </h1>
          <p className="font-mono text-[13px] break-words whitespace-pre-wrap">
            {detail}
          </p>
        </div>
      </div>
    );
  }
  if (!data) return null;

  return <Review game={data.game} />;
}

function Review({ game }: { game: ReviewData["game"] }) {
  const [state, dispatch] = useReducer(
    reviewReducer,
    { sans: game.moves.map((m) => m.san), player: game.player },
    initReview,
  );
  useReviewKeys(dispatch);
  const { layout, size, startDrag } = useBoardSize();
  const position = currentPosition(state);
  const movable = useMemo(
    () => ({
      dests: legalDests(position.fen),
      onMove: (from: Key, to: Key) => dispatch({ type: "pieceMove", from, to }),
    }),
    [position.fen],
  );

  const [engineOn, setEngineOn] = useState(true);
  const { result, current } = useStockfish(position.fen, engineOn);
  const marks = useMemo<Marks>(() => {
    const best = current ? result?.lines[0] : undefined;
    return {
      arrows: best ? [{ ...ghostMove(best.uci), kind: "ghost" }] : [],
      squares: [],
    };
  }, [current, result]);

  return (
    <ReviewLayout
      size={size}
      layout={layout}
      left={
        <>
          <GameInfo game={game} />
          <StockfishBox
            result={result}
            current={current}
            on={engineOn}
            onToggle={setEngineOn}
            onPlayLine={(sans) => dispatch({ type: "playLine", sans })}
          />
          <MoveList
            moves={game.moves}
            result={game.result}
            current={currentGamePly(state)}
            line={state.line}
            lineStep={currentLineStep(state)}
            onSelect={(ply) => dispatch({ type: "select", ply })}
            onSelectLine={(step) => dispatch({ type: "selectLine", step })}
          />
        </>
      }
      board={
        <>
          <div className="flex gap-2">
            <EvalBar
              score={result?.lines[0]?.score ?? null}
              player={game.player}
            />
            <Board
              position={position}
              orientation={state.orientation}
              marks={marks}
              movable={movable}
              onResizeStart={startDrag}
            />
          </div>
          <Controls dispatch={dispatch} />
        </>
      }
      right={<div className="min-h-0 flex-1 rounded-md bg-panel" />}
    />
  );
}
