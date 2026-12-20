import { describe, expect, it } from "vitest";
import { createSession, type Analysis } from "@/engine/session";

const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1";

function setup() {
  const sent: string[] = [];
  const results: Analysis[] = [];
  const session = createSession(
    (cmd) => sent.push(cmd),
    (r) => results.push(r),
  );
  const ready = () => {
    session.receive("uciok");
    session.receive("readyok");
  };
  return { sent, results, session, ready };
}

describe("startup", () => {
  it("sends uci, then options after uciok, then waits for readyok", () => {
    const { sent, session } = setup();
    session.start();
    expect(sent).toEqual(["uci"]);
    session.receive("uciok");
    expect(sent).toEqual(["uci", "setoption name MultiPV value 3", "isready"]);
  });

  it("holds an analyse request until readyok", () => {
    const { sent, session } = setup();
    session.start();
    session.analyse(START);
    session.receive("uciok");
    expect(sent.some((c) => c.startsWith("go"))).toBe(false);
    session.receive("readyok");
    expect(sent.slice(-2)).toEqual([`position fen ${START}`, "go depth 20"]);
  });
});

describe("analyse", () => {
  it("turns info lines into a result with White-side scores", () => {
    const { session, results, ready } = setup();
    session.start();
    ready();
    session.analyse(AFTER_E4);
    session.receive("info depth 10 multipv 1 score cp 30 pv e7e5 g1f3");
    session.receive("info depth 10 multipv 2 score cp 12 pv c7c5");
    expect(results.at(-1)).toEqual({
      fen: AFTER_E4,
      depth: 10,
      lines: [
        { score: { cp: -30 }, sans: ["e5", "Nf3"], uci: ["e7e5", "g1f3"] },
        { score: { cp: -12 }, sans: ["c5"], uci: ["c7c5"] },
      ],
    });
  });

  it("reports the depth of line 1", () => {
    const { session, results, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.receive("info depth 14 multipv 1 score cp 30 pv e2e4");
    session.receive("info depth 13 multipv 2 score cp 12 pv d2d4");
    expect(results.at(-1)?.depth).toBe(14);
  });

  it("stops the running search and starts the new one only after bestmove", () => {
    const { sent, session, results, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.analyse(AFTER_E4);
    expect(sent.at(-1)).toBe("stop");
    session.receive("info depth 18 multipv 1 score cp 30 pv e2e4");
    expect(results).toHaveLength(0);
    session.receive("bestmove e2e4");
    expect(sent.slice(-2)).toEqual([`position fen ${AFTER_E4}`, "go depth 20"]);
    session.receive("info depth 1 multipv 1 score cp 30 pv e7e5");
    expect(results.at(-1)?.fen).toBe(AFTER_E4);
  });

  it("starts one search for quick successive calls", () => {
    const { sent, session, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.analyse(AFTER_E4);
    session.analyse("8/8/8/8/8/8/8/K1k5 w - - 0 1");
    session.analyse(START);
    session.receive("bestmove e2e4");
    expect(sent.filter((c) => c.startsWith("go"))).toHaveLength(2);
    expect(sent.filter((c) => c === "stop")).toHaveLength(1);
    expect(sent.at(-2)).toBe(`position fen ${START}`);
  });

  it("null stops and starts nothing", () => {
    const { sent, session, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.analyse(null);
    expect(sent.at(-1)).toBe("stop");
    session.receive("bestmove e2e4");
    expect(sent.filter((c) => c.startsWith("go"))).toHaveLength(1);
  });

  it("null drops a pending position", () => {
    const { sent, session, results, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.analyse(AFTER_E4);
    session.analyse(null);
    session.receive("bestmove e2e4");
    expect(sent.filter((c) => c.startsWith("go"))).toHaveLength(1);
    session.receive("info depth 3 multipv 1 score cp 1 pv e2e4");
    expect(results).toHaveLength(0);
  });

  it("does not send stop when the search has finished", () => {
    const { sent, session, ready } = setup();
    session.start();
    ready();
    session.analyse(START);
    session.receive("bestmove e2e4");
    session.analyse(AFTER_E4);
    expect(sent).not.toContain("stop");
    expect(sent.at(-1)).toBe("go depth 20");
  });

  it("gives a result with no lines for bestmove (none)", () => {
    const { session, results, ready } = setup();
    const mated = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1";
    session.start();
    ready();
    session.analyse(mated);
    session.receive("info depth 0 score mate 0");
    session.receive("bestmove (none)");
    expect(results.at(-1)).toEqual({ fen: mated, depth: 0, lines: [] });
  });
});
