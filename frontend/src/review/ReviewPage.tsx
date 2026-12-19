import { useQuery } from "@tanstack/react-query";
import { ApiError, reviewQuery } from "@/api/review";
import { useMemo, useReducer } from "react";
import type { Key } from "@lichess-org/chessground/types";
import type { Review as ReviewData } from "@/api/types";
import { Board } from "@/board/Board";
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

  return (
    <ReviewLayout
      size={size}
      layout={layout}
      left={
        <>
          <GameInfo game={game} />
          <div className="h-[118px] shrink-0" />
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
            <div className="w-5 shrink-0" />
            <Board
              position={position}
              orientation={state.orientation}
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
