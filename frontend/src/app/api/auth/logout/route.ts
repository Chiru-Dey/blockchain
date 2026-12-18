import { cookies } from "next/headers";
import { SESSION_COOKIE } from "@/lib/auth/constants";

export async function POST(): Promise<Response> {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
  return Response.json({ ok: true });
}
