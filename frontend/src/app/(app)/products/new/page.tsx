import { redirect } from "next/navigation";
import { ProductCreateForm } from "@/components/products/product-create-form";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { requireUser } from "@/lib/auth/session";

export default async function NewProductPage() {
  const user = await requireUser();
  if (user.role !== "manufacturer") redirect("/products");

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        title="Register a product"
        description="Create an off-chain product record and request blockchain registration."
      />
      <Card className="p-5 sm:p-6">
        <ProductCreateForm />
      </Card>
    </div>
  );
}
