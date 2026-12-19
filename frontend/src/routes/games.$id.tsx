import { createFileRoute } from "@tanstack/react-router";
import { ReviewPage } from "@/review/ReviewPage";

export const Route = createFileRoute("/games/$id")({
  validateSearch: (search: Record<string, unknown>): { m?: number } => {
    const m = Number(search.m);
    return Number.isInteger(m) && m >= 0 && search.m !== "" ? { m } : {};
  },
  component: Page,
});

function Page() {
  const { id } = Route.useParams();
  const { m } = Route.useSearch();
  return <ReviewPage id={id} m={m} />;
}
