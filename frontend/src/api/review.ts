import { queryOptions } from "@tanstack/react-query";
import { fetchJson } from "./client";
import type { Review } from "./types";

export const reviewQuery = (id: string) =>
  queryOptions({
    queryKey: ["review", id],
    queryFn: () => fetchJson<Review>(`/api/games/${id}`),
  });
