import { cookies } from "next/headers";
import { NextRequest } from "next/server";
import { backendFetch } from "@/lib/api/backend";
import { SESSION_COOKIE } from "@/lib/auth/constants";

export async function POST(request: NextRequest): Promise<Response> {
  let body: { username?: string; password?: string };
  try {
    body = (await request.json()) as {
      username?: string;
      password?: string;
    };
  } catch {
    return Response.json(
      { detail: "Invalid request body" },
      { status: 400 },
    );
  }

  try {
    const form = new URLSearchParams({
      username: body.username ?? "",
      password: body.password ?? "",
    });
    const response = await backendFetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form,
    });
    const text = await response.text();
    if (!response.ok) {
      return new Response(text, {
        status: response.status,
        headers: { "Content-Type": "application/json" },
      });
    }

    const token = JSON.parse(text) as { access_token: string };
    const cookieStore = await cookies();
    cookieStore.set(SESSION_COOKIE, token.access_token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: 60 * 60,
    });

    return Response.json({ ok: true });
  } catch {
    return Response.json(
      { detail: "Backend service unavailable" },
      { status: 502 },
    );
  }
}
