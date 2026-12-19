import type { Review } from "@/api/types";
import type { Dispatch } from "react";
import type { Action, Hover, RailView, ReviewState } from "../state";
import { ExplanationView } from "./ExplanationView";

export function Rail({
  view,
  game,
  state,
  dispatch,
  setHover,
}: {
  view: RailView;
  game: Review["game"];
  state: ReviewState;
  dispatch: Dispatch<Action>;
  setHover: (hover: Hover | null) => void;
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md bg-panel">
      {view.kind === "explanation" && (
        <ExplanationView
          explanation={view.explanation}
          game={game}
          state={state}
          dispatch={dispatch}
          setHover={setHover}
        />
      )}
      {view.kind === "start" && <StartText />}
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
