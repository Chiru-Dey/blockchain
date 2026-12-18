import { cookies } from "next/headers";
import { NextRequest } from "next/server";
import { backendFetch } from "@/lib/api/backend";
import { SESSION_COOKIE } from "@/lib/auth/constants";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

async function proxy(
  request: NextRequest,
  context: RouteContext,
): Promise<Response> {
  const { path } = await context.params;
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  const headers = new Headers();

  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  if (token) headers.set("authorization", `Bearer ${token}`);

  let body: ArrayBuffer | undefined;
  if (request.method !== "GET" && request.method !== "HEAD") {
    body = await request.arrayBuffer();
  }

  try {
    const response = await backendFetch(`/${path.join("/")}`, {
      method: request.method,
      headers,
      body,
    });
    if (response.status === 401) {
      cookieStore.delete(SESSION_COOKIE);
    }

    const responseHeaders = new Headers();
    const contentDisposition = response.headers.get("content-disposition");
    const responseContentType = response.headers.get("content-type");
    if (contentDisposition) {
      responseHeaders.set("content-disposition", contentDisposition);
    }
    if (responseContentType) {
      responseHeaders.set("content-type", responseContentType);
    }

    return new Response(await response.arrayBuffer(), {
      status: response.status,
      headers: responseHeaders,
    });
  } catch {
    return Response.json(
      { detail: "Backend service unavailable" },
      { status: 502 },
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
