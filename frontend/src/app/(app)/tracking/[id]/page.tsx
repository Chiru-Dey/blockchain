import { CustodyTimeline } from "@/components/tracking/custody-timeline";
import { CustodyTransferForm } from "@/components/tracking/custody-transfer-form";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";

export default async function TrackingPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <div className="space-y-6">
      <PageHeader
        title="Custody tracking"
        description="Review the recorded journey and append a custody event if you currently own the product."
      />
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <CustodyTimeline productId={id} />
        <Card className="h-fit p-5">
          <h2 className="font-semibold">Record custody event</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            The backend requires the current owner and recipient user ID.
          </p>
          <div className="mt-5">
            <CustodyTransferForm productId={id} />
          </div>
        </Card>
      </div>
    </div>
  );
}
