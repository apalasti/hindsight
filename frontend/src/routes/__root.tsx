import type { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext, Outlet } from "@tanstack/react-router";
import { TooltipProvider } from "@/components/ui/tooltip";

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()(
  {
    component: () => (
      <TooltipProvider>
        <Outlet />
      </TooltipProvider>
    ),
    notFoundComponent: () => (
      <div className="grid h-screen place-items-center text-muted-foreground">
        Page not found
      </div>
    ),
  },
);
