import "server-only";

const backendBaseUrl = process.env.BACKEND_API_BASE_URL;

export class BackendError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "BackendError";
  }
}

function getBaseUrl(): string {
  if (!backendBaseUrl) {
    throw new Error("BACKEND_API_BASE_URL is not configured");
  }
  return backendBaseUrl.replace(/\/$/, "");
}

export async function backendFetch(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  return fetch(`${getBaseUrl()}${path.startsWith("/") ? path : `/${path}`}`, {
    ...init,
    cache: "no-store",
  });
}

export async function backendJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await backendFetch(path, init);
  if (!response.ok) {
    const body = await response.text();
    throw new BackendError(
      body || `Backend request failed (${response.status})`,
      response.status,
    );
  }
  return response.json() as Promise<T>;
}
