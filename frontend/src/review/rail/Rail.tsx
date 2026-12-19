import type { Review } from "@/api/types";
import type { RailView } from "../state";
import { ExplanationView } from "./ExplanationView";

export function Rail({ view, game }: { view: RailView; game: Review["game"] }) {
  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md bg-panel">
      {view.kind === "explanation" && (
        <ExplanationView explanation={view.explanation} game={game} />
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
