import { useQuery } from "@tanstack/react-query";
import { ApiError, reviewQuery } from "@/api/review";
import { useMemo, useReducer, useState } from "react";
import type { Review as ReviewData } from "@/api/types";
import { Board } from "@/board/Board";
import { EvalBar } from "@/board/EvalBar";
import { useStockfish } from "@/engine/useStockfish";
import { StockfishBox } from "./StockfishBox";
import { Controls } from "./Controls";
import { useReviewKeys } from "./keys";
import {
  boardMarks,
  currentPosition,
  feedbackAnchor,
  initReview,
  momentPly,
  moveListView,
  railView,
  reviewReducer,
  type Hover,
} from "./state";
import { Rail } from "./rail/Rail";
import { GameInfo } from "./GameInfo";
import { MoveList } from "./MoveList";
import { ReviewLayout } from "./ReviewLayout";
import { useBoardSize } from "./boardSize";
import { useExplain } from "./useExplain";

export function ReviewPage({ id, m }: { id: string; m?: number }) {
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

  return (
    <Review
      game={data.game}
      moments={data.moments}
      explanations={data.explanations}
      m={m}
    />
  );
}

function Review({
  game,
  moments,
  explanations,
  m,
}: {
  game: ReviewData["game"];
  moments: ReviewData["moments"];
  m?: number;
  explanations: ReviewData["explanations"];
}) {
  const [state, dispatch] = useReducer(
    reviewReducer,
    {
      sans: game.moves.map((move) => move.san),
      player: game.player,
      open: momentPly(moments, m),
    },
    initReview,
  );
  useReviewKeys(dispatch);
  const { layout, size, startDrag } = useBoardSize();
  const position = currentPosition(state);
  const explain = useExplain(game.id);

  const [engineOn, setEngineOn] = useState(true);
  const { lines, depth, score, best, fresh } = useStockfish(
    position.fen,
    engineOn,
  );
  const rail = useMemo(
    () => railView(state, explanations),
    [state, explanations],
  );
  const anchor = useMemo(
    () => feedbackAnchor(state, explanations),
    [state, explanations],
  );
  const [hover, setHover] = useState<Hover | null>(null);
  const marks = useMemo(
    () => boardMarks(state, best, hover),
    [state, best, hover],
  );

  return (
    <ReviewLayout
      size={size}
      layout={layout}
      left={
        <>
          <GameInfo game={game} />
          <StockfishBox
            lines={lines}
            depth={depth}
            fresh={fresh}
            on={engineOn}
            onToggle={setEngineOn}
            onPlayLine={(sans) => dispatch({ type: "playLine", sans })}
          />
          <MoveList
            moves={game.moves}
            result={game.result}
            moments={moments}
            view={moveListView(
              state,
              rail.kind === "explanation" ? rail.explanation : null,
            )}
            onOpenMoment={(ply) => dispatch({ type: "openMoment", ply })}
            onSelect={(ply) => dispatch({ type: "select", ply })}
            onSelectLine={(step) => dispatch({ type: "selectLine", step })}
          />
        </>
      }
      board={
        <>
          <div className="flex gap-2">
            <EvalBar score={score} player={game.player} />
            <Board
              position={position}
              orientation={state.orientation}
              marks={marks}
              onMove={(from, to) => dispatch({ type: "pieceMove", from, to })}
              onResizeStart={startDrag}
            />
          </div>
          <Controls dispatch={dispatch} />
        </>
      }
      right={
        <Rail
          view={rail}
          gameId={game.id}
          anchor={anchor}
          moments={moments}
          game={game}
          state={state}
          dispatch={dispatch}
          setHover={setHover}
          explainStatus={explain.status}
          onExplain={explain.start}
        />
      }
    />
  );
}
