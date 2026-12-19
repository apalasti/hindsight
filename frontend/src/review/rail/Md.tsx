import ReactMarkdown, { type Components } from "react-markdown";

const ALLOWED = ["p", "strong", "em", "a"];

const block: Components = { a: ({ children }) => <>{children}</> };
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
      components={isInline ? inline : block}
    >
      {text}
    </ReactMarkdown>
  );
}
