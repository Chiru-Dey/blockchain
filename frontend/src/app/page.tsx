import { VerificationClient } from "@/components/verification/verification-client";

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ product_id?: string }>;
}) {
  const params = await searchParams;
  return (
    <main className="mx-auto max-w-3xl p-4 py-10 sm:p-6 sm:py-16">
      <div className="mb-8">
        <p className="text-sm font-semibold text-primary">ChainTrace</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">
          Verify supply chain authenticity
        </h1>
        <p className="mt-3 text-sm text-muted-foreground">
          QR links from the backend open this public verification tool.
        </p>
      </div>
      <VerificationClient initialId={params.product_id ?? ""} />
    </main>
  );
}
