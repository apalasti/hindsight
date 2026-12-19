import { useQuery } from "@tanstack/react-query";
import { ApiError, reviewQuery } from "@/api/review";
import { useReducer } from "react";
import type { Review as ReviewData } from "@/api/types";
import { Board } from "@/board/Board";
import { Controls } from "./Controls";
import { useReviewKeys } from "./keys";
import {
  currentGamePly,
  currentPosition,
  initReview,
  reviewReducer,
} from "./state";
import { GameInfo } from "./GameInfo";
import { MoveList } from "./MoveList";
import { ReviewLayout } from "./ReviewLayout";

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

  return (
    <ReviewLayout
      left={
        <>
          <GameInfo game={game} />
          <div className="h-[118px] shrink-0" />
          <MoveList
            moves={game.moves}
            result={game.result}
            current={currentGamePly(state)}
            onSelect={(ply) => dispatch({ type: "select", ply })}
          />
        </>
      }
      board={
        <>
          <div className="flex gap-2">
            <div className="w-5 shrink-0" />
            <Board
              position={currentPosition(state)}
              orientation={state.orientation}
            />
          </div>
          <Controls dispatch={dispatch} />
        </>
      }
      right={<div className="h-full rounded-md bg-panel" />}
    />
  );
}
