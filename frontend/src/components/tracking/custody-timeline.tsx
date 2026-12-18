"use client";

import { useQuery } from "@tanstack/react-query";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { HashValue } from "@/components/ui/hash-value";
import { LoadingBlock } from "@/components/ui/loading";
import { apiFetch } from "@/lib/api/client";
import { formatDate } from "@/lib/utils";
import type { CustodyEvent } from "@/types/api";

export function CustodyTimeline({ productId }: { productId: string }) {
  const query = useQuery({
    queryKey: ["custody", productId],
    queryFn: () =>
      apiFetch<CustodyEvent[]>(`custody/${productId}/history`),
  });

  if (query.isLoading) return <LoadingBlock label="Loading custody history..." />;
  if (query.isError) {
    return (
      <Alert tone="error" title="Unable to load custody history">
        {query.error.message}
      </Alert>
    );
  }

  const events = query.data ?? [];
  if (!events.length) {
    return (
      <Card className="p-8 text-center">
        <p className="font-medium">No custody history</p>
        <p className="mt-1 text-sm text-muted-foreground">
          The first custody event has not been recorded.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      {[...events]
        .sort(
          (a, b) =>
            new Date(a.created_at).getTime() -
            new Date(b.created_at).getTime(),
        )
        .map((event, index) => (
          <Card key={event.id} className="relative p-5">
            {index < events.length - 1 && (
              <span className="absolute bottom-[-18px] left-7 h-5 w-px bg-border" />
            )}
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="font-semibold">{event.action}</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {event.location || "Location not provided"}
                </p>
                {event.notes && (
                  <p className="mt-2 text-sm">{event.notes}</p>
                )}
              </div>
              <div className="text-right">
                <p className="text-xs font-medium uppercase text-muted-foreground">
                  {event.tx_status}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {formatDate(event.created_at)}
                </p>
              </div>
            </div>
            <dl className="mt-5 grid gap-4 border-t border-border pt-4 sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium uppercase text-muted-foreground">
                  Actor ID
                </dt>
                <dd className="mt-1 break-all font-mono text-xs">
                  {event.actor_id || "Not provided"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase text-muted-foreground">
                  Actor role
                </dt>
                <dd className="mt-1 text-sm capitalize">
                  {event.actor_role || "Not provided"}
                </dd>
              </div>
              <HashValue label="Event hash" value={event.event_hash} />
              <HashValue
                label="Transaction hash"
                value={event.tx_hash}
                fallback="No transaction hash recorded"
              />
            </dl>
          </Card>
        ))}
    </div>
  );
}
