import { VerificationClient } from "@/components/verification/verification-client";
import { PageHeader } from "@/components/ui/page-header";

export default function FraudPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Fraud detection"
        description="Run the backend's public verification rules for a product ID."
      />
      <VerificationClient />
      <p className="text-xs text-muted-foreground">
        The backend exposes verification results, but no fraud-alert history
        endpoint is available.
      </p>
    </div>
  );
}
