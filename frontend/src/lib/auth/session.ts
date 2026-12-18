import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { BackendError, backendJson } from "@/lib/api/backend";
import { SESSION_COOKIE } from "@/lib/auth/constants";
import type { User } from "@/types/api";

export { SESSION_COOKIE };

export async function getSessionToken(): Promise<string | undefined> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_COOKIE)?.value;
}

export async function getCurrentUser(): Promise<User | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  if (!token) return null;

  try {
    return await backendJson<User>("/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch (error) {
    if (error instanceof BackendError && error.status === 401) {
      cookieStore.delete(SESSION_COOKIE);
      return null;
    }
    throw error;
  }
}

export async function requireUser(): Promise<User> {
  const user = await getCurrentUser();
  if (!user) redirect("/login");
  return user;
}
