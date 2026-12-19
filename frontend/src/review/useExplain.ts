import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { explainMove } from "@/api/explain";
import { ApiError } from "@/api/client";
import { reviewQuery } from "@/api/review";
import { withExplanation } from "./explanation";

export type ExplainStatus = "pending" | "failed";

export function useExplain(id: string) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<Record<number, ExplainStatus>>({});

  const setPly = (ply: number, value: ExplainStatus | null) =>
    setStatus((current) => {
      const { [ply]: _, ...rest } = current;
      return value === null ? rest : { ...rest, [ply]: value };
    });

  const start = (ply: number) => {
    if (status[ply] === "pending") return;
    setPly(ply, "pending");
    explainMove(id, ply).then(
      (explanation) => {
        queryClient.setQueryData(reviewQuery(id).queryKey, (review) =>
          review ? withExplanation(review, explanation) : review,
        );
        setPly(ply, null);
      },
      (error: unknown) => {
        console.error(
          "explain failed",
          error instanceof ApiError ? error.detail : error,
        );
        setPly(ply, "failed");
      },
    );
  };

  return { status, start };
}
