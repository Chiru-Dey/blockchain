"use client";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="mx-auto max-w-xl p-6 py-20">
      <Alert tone="error" title="Something went wrong">
        {error.message}
      </Alert>
      <Button type="button" onClick={reset} className="mt-4">
        Try again
      </Button>
    </main>
  );
}
