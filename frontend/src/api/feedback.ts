import { postJson } from "./client";

export type FeedbackIn = {
  text: string;
  ply: number | null;
  explanation: string | null;
};

export function sendFeedback(id: string, body: FeedbackIn): Promise<void> {
  return postJson<void>(`/api/games/${id}/feedback`, body);
}
