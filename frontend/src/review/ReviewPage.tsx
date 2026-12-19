import { useQuery } from "@tanstack/react-query";
import { ApiError, reviewQuery } from "@/api/review";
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

  const { game } = data;
  return (
    <ReviewLayout
      left={
        <>
          <GameInfo game={game} />
          <div className="h-[118px] shrink-0" />
          <MoveList moves={game.moves} result={game.result} />
        </>
      }
      board={<div className="flex-1 rounded-md bg-panel" />}
      right={<div className="h-full rounded-md bg-panel" />}
    />
  );
}
