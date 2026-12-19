import { useEffect, useMemo, useRef, useState } from "react";
import { createSession, type Analysis } from "./session";
import { viewFor, type EngineView } from "./view";
import { createEngineWorker } from "./worker";

type Session = ReturnType<typeof createSession>;

export function useStockfish(fen: string, on: boolean): EngineView {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [prevOn, setPrevOn] = useState(on);
  if (prevOn !== on) {
    setPrevOn(on);
    setAnalysis(null);
  }
  const session = useRef<Session | null>(null);

  useEffect(() => {
    const worker = createEngineWorker();
    let latest: Analysis | null = null;
    let frame = 0;
    const s = createSession(
      (command) => worker.postMessage(command),
      (a) => {
        latest = a;
        if (frame === 0)
          frame = requestAnimationFrame(() => {
            frame = 0;
            setAnalysis(latest);
          });
      },
    );
    worker.onmessage = (e: MessageEvent<string>) => s.receive(String(e.data));
    session.current = s;
    s.start();
    return () => {
      cancelAnimationFrame(frame);
      worker.terminate();
      session.current = null;
    };
  }, []);

  useEffect(() => {
    session.current?.analyse(on ? fen : null);
  }, [fen, on]);

  return useMemo(() => viewFor(on ? analysis : null, fen), [on, analysis, fen]);
}
