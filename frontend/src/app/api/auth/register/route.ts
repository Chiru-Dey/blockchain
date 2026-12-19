import { NextRequest } from "next/server";
import { backendFetch } from "@/lib/api/backend";

export async function POST(request: NextRequest): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return Response.json(
      { detail: "Invalid request body" },
      { status: 400 },
    );
  }

  try {
    const response = await backendFetch("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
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
