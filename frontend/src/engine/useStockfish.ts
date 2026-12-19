import { useEffect, useRef, useState } from "react";
import { createSession, type Result } from "./session";
import { createEngineWorker } from "./worker";

type Session = ReturnType<typeof createSession>;

export function useStockfish(
  fen: string,
  on: boolean,
): { result: Result | null; current: boolean } {
  const [result, setResult] = useState<Result | null>(null);
  const [prevOn, setPrevOn] = useState(on);
  if (prevOn !== on) {
    setPrevOn(on);
    setResult(null);
  }
  const session = useRef<Session | null>(null);

  useEffect(() => {
    const worker = createEngineWorker();
    let latest: Result | null = null;
    let frame = 0;
    const s = createSession(
      (command) => worker.postMessage(command),
      (r) => {
        latest = r;
        if (frame === 0)
          frame = requestAnimationFrame(() => {
            frame = 0;
            setResult(latest);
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

  if (!on) return { result: null, current: false };
  return { result, current: result?.fen === fen };
}
