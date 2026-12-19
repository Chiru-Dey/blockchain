import { VerificationClient } from "@/components/verification/verification-client";

export default async function VerificationResultPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <main className="mx-auto max-w-3xl p-4 py-10 sm:p-6 sm:py-16">
      <h1 className="mb-8 text-3xl font-bold tracking-tight">
        Product verification
      </h1>
      <VerificationClient initialId={id} />
    </main>
  );
}
