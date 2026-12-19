"use client";

import { Menu } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import type { User } from "@/types/api";

export function Header({
  user,
  onMenu,
  menuOpen,
}: {
  user: User;
  onMenu: () => void;
  menuOpen: boolean;
}) {
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-background/90 px-4 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenu}
          className="grid h-9 w-9 place-items-center rounded-lg border border-border lg:hidden"
          aria-label="Open navigation"
          aria-expanded={menuOpen}
          aria-controls="app-sidebar"
        >
          <Menu size={18} />
        </button>
        <div>
          <p className="text-sm font-semibold">{user.username}</p>
          <p className="text-xs capitalize text-muted-foreground">
            {user.role}
          </p>
        </div>
      </div>
      <ThemeToggle />
    </header>
  );
}
