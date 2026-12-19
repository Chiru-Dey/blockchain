import { cookies } from "next/headers";
import { backendFetch } from "@/lib/api/backend";
import { SESSION_COOKIE } from "@/lib/auth/constants";

export async function GET(): Promise<Response> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  if (!token) {
    return Response.json({ detail: "Not authenticated" }, { status: 401 });
  }

  try {
    const response = await backendFetch("/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (response.status === 401) {
      cookieStore.delete(SESSION_COOKIE);
    }
    const text = await response.text();
    return new Response(text, {
      status: response.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch {
    return Response.json(
      { detail: "Backend service unavailable" },
      { status: 502 },
    );
  }
}
