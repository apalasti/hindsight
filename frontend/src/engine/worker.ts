import js from "stockfish/bin/stockfish-19-lite-single.js?url";
import wasm from "stockfish/bin/stockfish-19-lite-single.wasm?url";

export const createEngineWorker = () =>
  new Worker(js + "#" + encodeURIComponent(new URL(wasm, location.href).href));
