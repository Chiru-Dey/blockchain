import { LogoutButton } from "@/components/layout/logout-button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { requireUser } from "@/lib/auth/session";

export default async function SettingsPage() {
  const user = await requireUser();
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        title="Account settings"
        description="View the account information returned by the backend."
      />
      <Card className="p-5 sm:p-6">
        <dl className="space-y-5">
          <div>
            <dt className="text-sm text-muted-foreground">Username</dt>
            <dd className="mt-1 font-semibold">{user.username}</dd>
          </div>
          <div>
            <dt className="text-sm text-muted-foreground">Role</dt>
            <dd className="mt-1 capitalize">{user.role}</dd>
          </div>
          <div>
            <dt className="text-sm text-muted-foreground">User ID</dt>
            <dd className="mt-1 break-all font-mono text-xs">{user.id}</dd>
          </div>
        </dl>
        <div className="mt-6 border-t border-border pt-5">
          <LogoutButton />
        </div>
      </Card>
      <p className="text-xs text-muted-foreground">
        Profile editing and password management are not supported by the current
        backend API.
      </p>
    </div>
  );
}
