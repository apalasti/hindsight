import type { Review } from "@/api/types";
import { moveLabel } from "../explanation";
import type { ExplainStatus } from "../useExplain";
import type { Anchor, RailView } from "../view";
import { ExplainButton } from "./ExplainButton";
import { ExplanationView } from "./ExplanationView";
import { FeedbackStrip } from "./FeedbackStrip";

export function Rail({
  view,
  gameId,
  anchor,
  game,
  explainStatus,
  onExplain,
}: {
  view: RailView;
  gameId: string;
  anchor: Anchor;
  game: Review["game"];
  explainStatus: Record<number, ExplainStatus>;
  onExplain: (ply: number) => void;
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md bg-panel">
      <div className="flex min-h-0 flex-1 flex-col">
        {view.kind === "explanation" && (
          <ExplanationView view={view} game={game} />
        )}
        {view.kind === "start" && <StartText />}
        {view.kind === "explain" && (
          <ExplainButton
            label={moveLabel(view.ply, game.moves[view.ply].san)}
            status={explainStatus[view.ply]}
            onClick={() => onExplain(view.ply)}
          />
        )}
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
