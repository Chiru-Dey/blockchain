"use client";

import { useQuery } from "@tanstack/react-query";
import { Download, ExternalLink, ShieldCheck } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { ButtonAnchor, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { LoadingBlock } from "@/components/ui/loading";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api/client";
import { formatDate, truncate } from "@/lib/utils";
import type { Integrity, Product } from "@/types/api";

export function ProductDetail({ id }: { id: string }) {
  const productQuery = useQuery({
    queryKey: ["product", id],
    queryFn: () => apiFetch<Product>(`products/${id}`),
  });
  const integrityQuery = useQuery({
    queryKey: ["integrity", id],
    queryFn: () => apiFetch<Integrity>(`products/${id}/integrity`),
  });

  if (productQuery.isLoading) return <LoadingBlock label="Loading product..." />;
  if (productQuery.isError) {
    return (
      <Alert tone="error" title="Unable to load product">
        {productQuery.error.message}
      </Alert>
    );
  }

  const product = productQuery.data;
  if (!product) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm text-muted-foreground">{product.brand}</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight">
            {product.name}
          </h1>
          <p className="mt-2 font-mono text-xs text-muted-foreground">
            {product.id}
          </p>
        </div>
        <StatusBadge status={product.tx_status} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="font-semibold">Product information</h2>
          <dl className="mt-5 space-y-4 text-sm">
            <div>
              <dt className="text-muted-foreground">Registered</dt>
              <dd className="mt-1 font-medium">
                {formatDate(product.created_at)}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Current owner ID</dt>
              <dd className="mt-1 break-all font-mono text-xs">
                {product.owner_id}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Data hash</dt>
              <dd className="mt-1 break-all font-mono text-xs">
                {product.data_hash}
              </dd>
            </div>
            {product.tx_hash && (
              <div>
                <dt className="text-muted-foreground">Transaction hash</dt>
                <dd className="mt-1 break-all font-mono text-xs">
                  {product.tx_hash}
                </dd>
              </div>
            )}
          </dl>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-2">
            <ShieldCheck size={19} className="text-primary" />
            <h2 className="font-semibold">Integrity check</h2>
          </div>
          {integrityQuery.isLoading ? (
            <p className="mt-5 text-sm text-muted-foreground">
              Checking stored and recomputed hashes...
            </p>
          ) : integrityQuery.isError ? (
            <p className="mt-5 text-sm text-red-600">
              {integrityQuery.error.message}
            </p>
          ) : (
            <div className="mt-5">
              <Alert
                tone={integrityQuery.data?.matches ? "success" : "error"}
                title={
                  integrityQuery.data?.matches
                    ? "Stored data matches"
                    : "Hash mismatch detected"
                }
              >
                {integrityQuery.data?.matches
                  ? "The recomputed hash matches the stored product hash."
                  : "The recomputed hash differs from the stored product hash."}
              </Alert>
              <p className="mt-4 break-all font-mono text-xs text-muted-foreground">
                {truncate(integrityQuery.data?.recomputed_hash ?? "", 24)}
              </p>
            </div>
          )}
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="font-semibold">Attributes</h2>
        <pre className="mt-4 overflow-x-auto rounded-lg bg-muted p-4 text-xs">
          {JSON.stringify(product.attributes, null, 2)}
        </pre>
      </Card>

      <div className="flex flex-wrap gap-3">
        <ButtonAnchor
          href={`/api/backend/products/${id}/qr`}
          download
        >
          <Download size={17} />
          Download QR
        </ButtonAnchor>
        <ButtonLink href={`/tracking/${id}`} variant="secondary">
          <ExternalLink size={17} />
          View custody history
        </ButtonLink>
      </div>
    </div>
  );
}
