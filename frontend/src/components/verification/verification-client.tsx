"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleAlert, Search, ShieldAlert } from "lucide-react";
import { useCallback, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { LoadingBlock } from "@/components/ui/loading";
import { QrScanner } from "@/components/verification/qr-scanner";
import { apiFetch } from "@/lib/api/client";
import type { VerificationResult } from "@/types/api";

export function VerificationClient({
  initialId = "",
}: {
  initialId?: string;
}) {
  const [input, setInput] = useState(initialId);
  const [activeId, setActiveId] = useState(initialId);

  const query = useQuery({
    queryKey: ["verification", activeId],
    queryFn: () => apiFetch<VerificationResult>(`verify/${activeId}`),
    enabled: Boolean(activeId),
  });

  function submit(event?: React.FormEvent) {
    event?.preventDefault();
    const id = input.trim();
    if (id) setActiveId(id);
  }

  const handleScan = useCallback((id: string) => {
    setInput(id);
    setActiveId(id);
  }, []);

  const result = query.data;
  const statusTone =
    result?.status === "GENUINE"
      ? "text-emerald-600"
      : result?.status === "TAMPERED"
        ? "text-red-600"
        : "text-amber-600";
  const StatusIcon =
    result?.status === "GENUINE"
      ? CheckCircle2
      : result?.status === "TAMPERED"
        ? ShieldAlert
        : CircleAlert;

  return (
    <div className="space-y-6">
      <Card className="p-5 sm:p-6">
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="product-id" className="mb-1.5 block text-sm font-medium">
              Product ID
            </label>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Input
                id="product-id"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder="Enter the product ID from a QR code"
              />
              <Button type="submit" disabled={!input.trim()}>
                <Search size={17} />
                Verify
              </Button>
            </div>
          </div>
          <QrScanner onScan={handleScan} />
        </form>
      </Card>

      {query.isLoading && <LoadingBlock label="Verifying product..." />}
      {query.isError && (
        <Card className="p-5">
          <p className="font-semibold text-red-600">Verification failed</p>
          <p className="mt-1 text-sm text-muted-foreground">
            {query.error.message}
          </p>
        </Card>
      )}
      {result && (
        <Card className="p-5 sm:p-6">
          <div className="flex items-start gap-4">
            <StatusIcon className={statusTone} size={34} />
            <div>
              <p className="text-xs font-semibold uppercase text-muted-foreground">
                Verification result
              </p>
              <h2 className={`mt-1 text-2xl font-bold ${statusTone}`}>
                {result.status}
              </h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {result.status === "GENUINE"
                  ? "The product record has no reported fraud flags."
                  : result.status === "TAMPERED"
                    ? "The product record has a reported hash mismatch."
                    : "The backend reported an incomplete or suspicious result."}
              </p>
            </div>
          </div>

          <div className="mt-6 grid gap-4 border-t border-border pt-5 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">Product</p>
              <p className="mt-1 font-semibold">{result.product.name}</p>
              <p className="text-sm text-muted-foreground">
                {result.product.brand}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Chain verified</p>
              <p className="mt-1 font-semibold">
                {result.chain_verified ? "Yes" : "No"}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">
                Scans in the last hour
              </p>
              <p className="mt-1 font-semibold">
                {result.scan_count_last_hour}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Reported flags</p>
              <p className="mt-1 font-semibold">
                {result.flags.length ? result.flags.join(", ") : "None"}
              </p>
            </div>
          </div>

          <details className="mt-5 border-t border-border pt-5">
            <summary className="cursor-pointer text-sm font-semibold">
              Product attributes
            </summary>
            <pre className="mt-3 overflow-x-auto rounded-lg bg-muted p-4 text-xs">
              {JSON.stringify(result.product.attributes, null, 2)}
            </pre>
          </details>
        </Card>
      )}
    </div>
  );
}
