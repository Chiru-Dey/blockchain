export type ApiErrorKind =
  | "authentication"
  | "authorization"
  | "validation"
  | "not_found"
  | "server"
  | "network"
  | "unknown";

export interface ApiErrorDetails {
  message: string;
  status: number;
  kind: ApiErrorKind;
  fieldErrors?: Record<string, string[]>;
}

export class ApiError extends Error {
  readonly status: number;
  readonly kind: ApiErrorKind;
  readonly fieldErrors?: Record<string, string[]>;

  constructor(details: ApiErrorDetails) {
    super(details.message);
    this.name = "ApiError";
    this.status = details.status;
    this.kind = details.kind;
    this.fieldErrors = details.fieldErrors;
  }
}

type ValidationError = {
  loc?: unknown[];
  msg?: unknown;
  message?: unknown;
};

function statusKind(status: number): ApiErrorKind {
  if (status === 401) return "authentication";
  if (status === 403) return "authorization";
  if (status === 404) return "not_found";
  if (status === 422) return "validation";
  if (status >= 500) return "server";
  return "unknown";
}

function statusMessage(status: number): string {
  if (status === 400) return "The request was invalid. Please check your input.";
  if (status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (status === 403) {
    return "You do not have permission to perform this action.";
  }
  if (status === 404) return "The requested resource was not found.";
  if (status === 422) {
    return "Please check the provided information and try again.";
  }
  if (status === 502) {
    return "The backend service is unavailable. Please try again.";
  }
  if (status >= 500) {
    return "The server encountered an unexpected problem. Please try again.";
  }
  return "The request could not be completed. Please try again.";
}

function cleanText(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const text = value.trim();
  return text || undefined;
}

function formatField(loc: unknown[]): string {
  const parts = loc
    .filter(
      (item): item is string | number =>
        typeof item === "string" || typeof item === "number",
    )
    .filter(
      (item) =>
        item !== "body" &&
        item !== "query" &&
        item !== "path" &&
        item !== "header",
    )
    .map(String);

  if (!parts.length) return "";
  return parts
    .join(".")
    .replace(/([A-Z])/g, " $1")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function parseValidationErrors(
  detail: unknown[],
): { message: string; fieldErrors: Record<string, string[]> } | undefined {
  const messages: string[] = [];
  const fieldErrors: Record<string, string[]> = {};

  for (const item of detail) {
    if (!item || typeof item !== "object") continue;
    const error = item as ValidationError;
    const message = cleanText(error.msg) ?? cleanText(error.message);
    if (!message) continue;

    const field = Array.isArray(error.loc) ? formatField(error.loc) : "";
    const formatted = field ? `${field}: ${message}` : message;
    messages.push(formatted);

    if (field) {
      fieldErrors[field] ??= [];
      fieldErrors[field].push(message);
    }
  }

  if (!messages.length) return undefined;
  return { message: messages.join(" "), fieldErrors };
}

function extractDetail(body: unknown): {
  message?: string;
  fieldErrors?: Record<string, string[]>;
} {
  if (typeof body === "string") {
    return { message: cleanText(body) };
  }
  if (!body || typeof body !== "object") return {};

  const record = body as Record<string, unknown>;
  const detail = record.detail;

  if (typeof detail === "string") {
    return { message: cleanText(detail) };
  }
  if (Array.isArray(detail)) {
    return parseValidationErrors(detail) ?? {};
  }
  if (detail && typeof detail === "object") {
    const detailRecord = detail as Record<string, unknown>;
    return {
      message:
        cleanText(detailRecord.msg) ??
        cleanText(detailRecord.message) ??
        cleanText(detailRecord.error),
    };
  }

  return {
    message:
      cleanText(record.message) ??
      cleanText(record.error) ??
      cleanText(record.msg),
  };
}

function normalizeAuthenticationMessage(
  message: string,
  status: number,
): string {
  if (status !== 401) return message;
  const normalized = message.toLowerCase();
  if (
    normalized.includes("incorrect username") ||
    normalized.includes("invalid credentials") ||
    normalized.includes("authentication failed")
  ) {
    return message;
  }
  if (
    normalized.includes("could not validate credentials") ||
    normalized.includes("expired") ||
    normalized.includes("not authenticated")
  ) {
    return statusMessage(status);
  }
  return message;
}

export async function parseApiErrorResponse(
  response: Response,
  fallbackMessage?: string,
): Promise<ApiError> {
  let body: unknown;

  try {
    const text = await response.text();
    body = text ? JSON.parse(text) : undefined;
  } catch {
    body = undefined;
  }

  const extracted = extractDetail(body);
  const kind = statusKind(response.status);
  const fallback =
    fallbackMessage ?? statusMessage(response.status);
  const backendMessage =
    response.status >= 500 ? undefined : extracted.message;
  const message = normalizeAuthenticationMessage(
    backendMessage ?? fallback,
    response.status,
  );

  return new ApiError({
    message,
    status: response.status,
    kind,
    fieldErrors: extracted.fieldErrors,
  });
}

export function toApiError(
  error: unknown,
  fallbackMessage = "Unable to reach the backend. Please try again.",
): ApiError {
  if (error instanceof ApiError) return error;
  return new ApiError({
    message: fallbackMessage,
    status: 0,
    kind: "network",
  });
}
