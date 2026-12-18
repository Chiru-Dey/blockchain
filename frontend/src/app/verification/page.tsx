import { VerificationClient } from "@/components/verification/verification-client";

export default function VerificationPage() {
  return (
    <main className="mx-auto max-w-3xl p-4 py-10 sm:p-6 sm:py-16">
      <div className="mb-8">
        <p className="text-sm font-semibold text-primary">Public verification</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">
          Verify a product
        </h1>
        <p className="mt-3 text-sm text-muted-foreground">
          Enter a product ID or scan a ChainTrace QR code.
        </p>
      </div>
      <VerificationClient />
    </main>
  );
}
