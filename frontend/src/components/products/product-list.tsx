"use client";

import { useQuery } from "@tanstack/react-query";
import { PackagePlus, Search } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api/client";
import { formatDate } from "@/lib/utils";
import type { Product, TxStatus } from "@/types/api";

export function ProductList({ canCreate }: { canCreate: boolean }) {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | TxStatus>("all");
  const query = useQuery({
    queryKey: ["products"],
    queryFn: () => apiFetch<Product[]>("products"),
  });

  const filtered = useMemo(() => {
    const term = search.toLowerCase();
    return (query.data ?? []).filter(
      (product) =>
        (filter === "all" || product.tx_status === filter) &&
        (product.name.toLowerCase().includes(term) ||
          product.brand.toLowerCase().includes(term) ||
          product.id.toLowerCase().includes(term)),
    );
  }, [filter, query.data, search]);

  if (query.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-11 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }
  if (query.isError) {
    return (
      <Alert tone="error" title="Unable to load products">
        {query.error.message}
      </Alert>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search
            size={17}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="pl-9"
            placeholder="Search name, brand, or product ID"
          />
        </div>
        <select
          value={filter}
          onChange={(event) =>
            setFilter(event.target.value as "all" | TxStatus)
          }
          className="h-11 rounded-lg border border-border bg-background px-3 text-sm"
        >
          <option value="all">All statuses</option>
          <option value="pending">Pending</option>
          <option value="confirmed">Confirmed</option>
          <option value="failed">Failed</option>
        </select>
        {canCreate && (
          <Link href="/products/new">
            <Button>
              <PackagePlus size={17} />
              Register product
            </Button>
          </Link>
        )}
      </div>

      <Card className="overflow-hidden">
        {filtered.length === 0 ? (
          <div className="py-16 text-center">
            <p className="font-medium">No products found</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Try changing your search or status filter.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-muted/50 text-xs uppercase text-muted-foreground">
                <tr>
                  <th className="px-5 py-3">Product</th>
                  <th className="px-5 py-3">Brand</th>
                  <th className="px-5 py-3">Created</th>
                  <th className="px-5 py-3">Chain status</th>
                  <th className="px-5 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filtered.map((product) => (
                  <tr key={product.id}>
                    <td className="px-5 py-4">
                      <p className="font-medium">{product.name}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {product.id}
                      </p>
                    </td>
                    <td className="px-5 py-4">{product.brand}</td>
                    <td className="px-5 py-4 text-muted-foreground">
                      {formatDate(product.created_at)}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge status={product.tx_status} />
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        href={`/products/${product.id}`}
                        className="font-semibold text-primary"
                      >
                        View
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
