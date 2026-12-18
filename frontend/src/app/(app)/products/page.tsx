import { ProductList } from "@/components/products/product-list";
import { PageHeader } from "@/components/ui/page-header";
import { requireUser } from "@/lib/auth/session";

export default async function ProductsPage() {
  const user = await requireUser();
  return (
    <div className="space-y-6">
      <PageHeader
        title="Products"
        description="View products owned by this account and filter by blockchain status."
      />
      <ProductList canCreate={user.role === "manufacturer"} />
    </div>
  );
}
