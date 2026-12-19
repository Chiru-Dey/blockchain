"use client";

import { useQuery } from "@tanstack/react-query";
import { Box, CheckCircle2, Clock3, XCircle } from "lucide-react";
import Link from "next/link";
import { StatusChart } from "@/components/dashboard/status-chart";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api/client";
import { formatDate } from "@/lib/utils";
import type { Product, User } from "@/types/api";

export function DashboardClient({ user }: { user: User }) {
  const query = useQuery({
    queryKey: ["products"],
    queryFn: () => apiFetch<Product[]>("products"),
  });

  if (query.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-9 w-64" />
        <Skeleton className="h-5 w-96 max-w-full" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-28" />
          ))}
        </div>
        <div className="grid gap-6 xl:grid-cols-[1fr_420px]">
          <Skeleton className="h-80" />
          <Skeleton className="h-80" />
        </div>
      </div>
    );
  }
  if (query.isError) {
    return (
      <Alert tone="error" title="Unable to load dashboard">
        {query.error.message}
      </Alert>
    );
  }

  const products = query.data ?? [];
  const statusCounts = {
    pending: products.filter((p) => p.tx_status === "pending").length,
    confirmed: products.filter((p) => p.tx_status === "confirmed").length,
    failed: products.filter((p) => p.tx_status === "failed").length,
  };
  const chartData = [
    { name: "Pending", value: statusCounts.pending },
    { name: "Confirmed", value: statusCounts.confirmed },
    { name: "Failed", value: statusCounts.failed },
  ].filter((item) => item.value > 0);

  const stats = [
    {
      label: "Owned products",
      value: products.length,
      icon: Box,
      color: "text-indigo-600",
    },
    {
      label: "Confirmed",
      value: statusCounts.confirmed,
      icon: CheckCircle2,
      color: "text-emerald-600",
    },
    {
      label: "Pending",
      value: statusCounts.pending,
      icon: Clock3,
      color: "text-amber-600",
    },
    {
      label: "Failed",
      value: statusCounts.failed,
      icon: XCircle,
      color: "text-red-600",
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          Welcome, {user.username}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Your owner-scoped products and blockchain transaction status.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label} className="p-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">{stat.label}</p>
                <p className="mt-2 text-3xl font-bold">{stat.value}</p>
              </div>
              <stat.icon className={stat.color} size={24} />
            </div>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1fr_420px]">
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-semibold">Recent registrations</h2>
              <p className="text-sm text-muted-foreground">
                Latest products owned by this account
              </p>
            </div>
            <Link href="/products" className="text-sm font-semibold text-primary">
              View all
            </Link>
          </div>
          {products.length === 0 ? (
            <p className="py-12 text-center text-sm text-muted-foreground">
              No products are registered to this account.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {[...products]
                .sort(
                  (a, b) =>
                    new Date(b.created_at).getTime() -
                    new Date(a.created_at).getTime(),
                )
                .slice(0, 5)
                .map((product) => (
                  <Link
                    key={product.id}
                    href={`/products/${product.id}`}
                    className="flex items-center justify-between gap-4 py-4"
                  >
                    <div>
                      <p className="font-medium">{product.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {product.brand} · {formatDate(product.created_at)}
                      </p>
                    </div>
                    <StatusBadge status={product.tx_status} />
                  </Link>
                ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="font-semibold">Blockchain status</h2>
          <p className="text-sm text-muted-foreground">
            Distribution of current transaction states
          </p>
          {chartData.length ? (
            <StatusChart data={chartData} />
          ) : (
            <p className="py-16 text-center text-sm text-muted-foreground">
              No transaction status data yet.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
