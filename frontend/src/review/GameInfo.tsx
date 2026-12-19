import type { Review } from "@/api/types";
import type { Color } from "@/chess/position";
import { formatTimeControl, outcome } from "@/lib/format";

type Game = Review["game"];

function PlayerRow({
  color,
  side,
  you,
}: {
  color: Color;
  side: Game["white"];
  you: boolean;
}) {
  return (
    <div className="flex h-6 items-center gap-2">
      <span
        className={
          color === "white"
            ? "size-2.5 shrink-0 rounded-full bg-[#eeeae3]"
            : "size-2.5 shrink-0 rounded-full bg-[#111] ring-1 ring-[#5a554e]"
        }
      />
      <span className="truncate font-semibold text-strong">{side.name}</span>
      {side.rating !== null && (
        <span className="text-muted-foreground tabular-nums">
          {side.rating}
        </span>
      )}
      {you && (
        <span className="ml-auto rounded-[3px] border border-line-2 px-[5px] text-[11px] leading-4 text-muted-foreground">
          you
        </span>
      )}
    </div>
  );
}

const link = "text-link hover:underline";

export function GameInfo({ game }: { game: Game }) {
  const won = outcome(game.result, game.player);
  return (
    <div className="shrink-0 px-1 pt-0.5 pb-1 text-[13px]">
      <PlayerRow
        color="white"
        side={game.white}
        you={game.player === "white"}
      />
      <PlayerRow
        color="black"
        side={game.black}
        you={game.player === "black"}
      />
      <div className="mt-1.5 text-[12px] leading-[1.6] text-muted-foreground">
        <div>
          {formatTimeControl(game.timeControl)} · {game.date}
        </div>
        <div>
          {[game.result, won].filter(Boolean).join(" · ")}
          {game.url && (
            <>
              {" · "}
              <a
                className={link}
                href={game.url}
                target="_blank"
                rel="noopener"
              >
                chess.com
              </a>
            </>
          )}
          {" · "}
          <a
            className={link}
            href="https://github.com/apalasti/hindsight"
            target="_blank"
            rel="noopener"
          >
            source
          </a>
        </div>
      </div>
    </div>
  );
}
