import type { Moment, Review } from "@/api/types";
import type { Dispatch } from "react";
import {
  nextMoment,
  type Anchor,
  type Action,
  type Hover,
  type RailView,
  type ReviewState,
} from "../state";
import { ExplanationView } from "./ExplanationView";
import { FeedbackStrip } from "./FeedbackStrip";

export function Rail({
  view,
  gameId,
  anchor,
  moments,
  game,
  state,
  dispatch,
  setHover,
}: {
  view: RailView;
  gameId: string;
  anchor: Anchor;
  moments: Moment[];
  game: Review["game"];
  state: ReviewState;
  dispatch: Dispatch<Action>;
  setHover: (hover: Hover | null) => void;
}) {
  const moment =
    view.kind === "explanation"
      ? (moments.find((m) => m.ply === view.explanation.ply) ?? null)
      : null;
  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md bg-panel">
      <div className="flex min-h-0 flex-1 flex-col">
        {view.kind === "explanation" && (
          <ExplanationView
            explanation={view.explanation}
            moment={moment}
            next={moment && nextMoment(moments, moment.ply)}
            game={game}
            state={state}
            dispatch={dispatch}
            setHover={setHover}
          />
        )}
        {view.kind === "start" && <StartText />}
        {view.kind === "empty" && <div className="flex-1" />}
      </div>
      <FeedbackStrip gameId={gameId} anchor={anchor} />
    </div>
  );
}

function StartText() {
  return (
    <div className="grid flex-1 place-items-center p-6 text-center text-muted-foreground">
      Select a move on the board or in the move list.
    </div>
  );
}
