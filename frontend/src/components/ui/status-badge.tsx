import { Badge } from "@/components/ui/badge";
import type { TxStatus } from "@/types/api";

export function StatusBadge({ status }: { status: TxStatus }) {
  return (
    <Badge
      className={
        status === "confirmed"
          ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
          : status === "failed"
            ? "border-red-300 bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300"
            : "border-amber-300 bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
      }
    >
      {status}
    </Badge>
  );
}
