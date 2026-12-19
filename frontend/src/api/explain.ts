import { postJson } from "./client";
import type { Explanation } from "./types";

export function explainMove(id: string, ply: number): Promise<Explanation> {
  return postJson<Explanation>(`/api/games/${id}/explain`, { ply });
}
