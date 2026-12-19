import { parseInfo, pvToSans, whiteScore, type Score } from "./uci";

export type EngineLine = { score: Score; sans: string[]; uci: string[] };
export type Result = { fen: string; depth: number; lines: EngineLine[] };

const DEPTH = 20;
const MULTI_PV = 3;

const turnOf = (fen: string) => (fen.split(" ")[1] === "b" ? "black" : "white");

export function createSession(
  send: (command: string) => void,
  onResult: (result: Result) => void,
) {
  let ready = false;
  let want: string | null = null;
  let running: string | null = null;
  let stopping = false;
  let finished: string | null = null;
  let slots: (EngineLine | undefined)[] = [];
  let depth = 0;

  function sync() {
    if (!ready) return;
    if (running !== null) {
      if (!stopping && running !== want) {
        send("stop");
        stopping = true;
      }
      return;
    }
    if (want === null || want === finished) return;
    running = want;
    slots = [];
    depth = 0;
    send(`position fen ${want}`);
    send(`go depth ${DEPTH}`);
  }

  function emit(fen: string) {
    onResult({ fen, depth, lines: slots.filter((l) => l !== undefined) });
  }

  return {
    start() {
      send("uci");
    },
    analyse(fen: string | null) {
      want = fen;
      if (fen === null) finished = null;
      sync();
    },
    receive(line: string) {
      if (line === "uciok") {
        send(`setoption name MultiPV value ${MULTI_PV}`);
        send("isready");
      } else if (line === "readyok") {
        ready = true;
        sync();
      } else if (line.startsWith("bestmove")) {
        const fen = running;
        const dropped = stopping;
        running = null;
        stopping = false;
        finished = dropped ? null : fen;
        if (fen !== null && !dropped && line.startsWith("bestmove (none)")) {
          slots = [];
          depth = 0;
          emit(fen);
        }
        sync();
      } else if (running !== null && !stopping) {
        const info = parseInfo(line);
        if (!info || info.multipv > MULTI_PV) return;
        slots[info.multipv - 1] = {
          score: whiteScore(info.score, turnOf(running)),
          sans: pvToSans(running, info.pv),
          uci: info.pv,
        };
        if (info.multipv === 1) depth = info.depth;
        emit(running);
      }
    },
  };
}
