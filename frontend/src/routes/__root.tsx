import type { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext, Outlet } from "@tanstack/react-router";

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()(
  {
    component: () => <Outlet />,
    notFoundComponent: () => (
      <div className="grid h-screen place-items-center text-muted-foreground">
        Page not found
      </div>
    ),
  },
);
