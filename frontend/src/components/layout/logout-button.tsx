"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";

export function LogoutButton({ compact = false }: { compact?: boolean }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);

  async function logout() {
    setPending(true);
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }

  return (
    <Button
      type="button"
      onClick={logout}
      disabled={pending}
      variant="ghost"
      size="sm"
      className={compact ? "w-full justify-start" : ""}
    >
      <LogOut size={16} />
      {pending ? "Signing out..." : "Sign out"}
    </Button>
  );
}
