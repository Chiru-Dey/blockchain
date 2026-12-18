import {
  ApiError,
  parseApiErrorResponse,
  toApiError,
} from "@/lib/api/error-parser";

export { ApiError };

function redirectToLogin(): void {
  if (typeof window === "undefined") return;
  const next = `${window.location.pathname}${window.location.search}`;
  window.location.replace(`/login?next=${encodeURIComponent(next)}`);
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const baseUrl =
    process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/backend";
  let response: Response;
  try {
    response = await fetch(
      `${baseUrl.replace(/\/$/, "")}/${path.replace(/^\/+/, "")}`,
      {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...init?.headers,
        },
      },
    );
  } catch (error) {
    throw toApiError(error);
  }

  if (!response.ok) {
    const error = await parseApiErrorResponse(response);
    if (error.status === 401) redirectToLogin();
    throw error;
  }

  return response.json() as Promise<T>;
}
