import type { Key } from "@lichess-org/chessground/types";

export type Ref =
  | { kind: "path"; sans: string[] }
  | { kind: "game"; ply: number }
  | { kind: "square"; square: Key };

const SAN =
  /^(O-O(-O)?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h](x[a-h])?[1-8](=[QRBN])?)[+#]?$/;
const SQUARE = /^[a-h][1-8]$/;
const GAME = /^@game:(\d+)$/;

export function parseRef(href: string): Ref | null {
  let decoded: string;
  try {
    decoded = decodeURIComponent(href);
  } catch {
    return null;
  }
  const colon = decoded.indexOf(":");
  const scheme = decoded.slice(0, colon);
  const body = decoded.slice(colon + 1);
  if (scheme === "sq") {
    return SQUARE.test(body) ? { kind: "square", square: body as Key } : null;
  }
  if (scheme !== "move") return null;
  const game = GAME.exec(body);
  if (game) return { kind: "game", ply: Number(game[1]) };
  const sans = body.split(",");
  return sans.every((san) => SAN.test(san)) ? { kind: "path", sans } : null;
}
