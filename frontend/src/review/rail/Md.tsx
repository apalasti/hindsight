import { useContext } from "react";
import ReactMarkdown, {
  defaultUrlTransform,
  type Components,
} from "react-markdown";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { parseRef } from "../ref";
import { RailActionsContext } from "./RailActions";

const ALLOWED = ["p", "strong", "em", "a"];

const urlTransform = (url: string) =>
  /^(move|sq):/.test(url) ? url : defaultUrlTransform(url);

function RefLink({
  href,
  children,
}: {
  href?: string;
  children?: React.ReactNode;
}) {
  const api = useContext(RailActionsContext);
  const ref = href ? parseRef(href) : null;
  if (ref === null) return <>{children}</>;

  if (ref.kind === "square") {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            className="cursor-default underline decoration-faint decoration-dotted decoration-1 hover:text-strong hover:decoration-miss"
            onMouseEnter={() =>
              api.hover({ kind: "square", square: ref.square })
            }
            onMouseLeave={() => api.hover(null)}
          >
            {children}
          </span>
        </TooltipTrigger>
        <TooltipContent>Hover: show this square on the board</TooltipContent>
      </Tooltip>
    );
  }

  const target = api.resolve(ref);
  if (target === null) return <>{children}</>;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          className="cursor-pointer rounded-[3px] px-px font-semibold whitespace-nowrap text-link underline-offset-3 hover:bg-[rgba(121,174,227,.16)] hover:underline"
          onMouseEnter={() =>
            api.hover({
              kind: "move",
              from: target.arrow[0],
              to: target.arrow[1],
            })
          }
          onMouseLeave={() => api.hover(null)}
          onClick={() => api.play(target)}
        >
          {children}
        </button>
      </TooltipTrigger>
      <TooltipContent>
        Hover: see it on the board. Click: play the line up to it.
      </TooltipContent>
    </Tooltip>
  );
}

const block: Components = { a: RefLink };
const inline: Components = { ...block, p: ({ children }) => <>{children}</> };

export function Md({
  text,
  inline: isInline,
}: {
  text: string;
  inline?: boolean;
}) {
  return (
    <ReactMarkdown
      allowedElements={ALLOWED}
      unwrapDisallowed
      urlTransform={urlTransform}
      components={isInline ? inline : block}
    >
      {text}
    </ReactMarkdown>
  );
}
