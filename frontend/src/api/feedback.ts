import { fetchJson } from "./review";

export type FeedbackIn = {
  text: string;
  ply: number | null;
  explanation: string | null;
};

export function sendFeedback(id: string, body: FeedbackIn): Promise<void> {
  return fetchJson<void>(`/api/games/${id}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
