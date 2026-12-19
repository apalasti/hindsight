import { fetchJson } from "./review";
import type { Explanation } from "./types";

export function explainMove(id: string, ply: number): Promise<Explanation> {
  return fetchJson<Explanation>(`/api/games/${id}/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ply }),
  });
}
