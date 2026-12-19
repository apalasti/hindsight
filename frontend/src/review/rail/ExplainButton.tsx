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
      <button
        type="button"
        disabled={pending}
        onClick={onClick}
        className="cursor-pointer rounded-md bg-[#3b7bbf] px-[22px] py-2.5 text-[15px] font-semibold text-white enabled:hover:bg-[#4689cf] disabled:cursor-default disabled:opacity-70"
      >
        {pending ? "Explaining…" : `Explain ${label}`}
      </button>
      <p
        role="status"
        className="min-h-[1.5em] max-w-[260px] text-center text-[13px] text-muted-foreground"
      >
        {status === "failed" ? "Could not explain this move" : ""}
      </p>
    </div>
  );
}
