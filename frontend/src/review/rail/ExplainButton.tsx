import { Button } from "@/components/ui/button";
import type { ExplainStatus } from "../useExplain";

export function ExplainButton({
  label,
  status,
  onClick,
}: {
  label: string;
  status: ExplainStatus | undefined;
  onClick: () => void;
}) {
  const pending = status === "pending";
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6">
      <Button
        disabled={pending}
        onClick={onClick}
        className="h-auto px-[22px] py-2.5 text-[15px] font-semibold"
      >
        {pending ? "Explaining…" : `Explain ${label}`}
      </Button>
      <p
        role="status"
        className="min-h-[1.5em] max-w-[260px] text-center text-[13px] text-muted-foreground"
      >
        {status === "failed" ? "Could not explain this move" : ""}
      </p>
    </div>
  );
}
