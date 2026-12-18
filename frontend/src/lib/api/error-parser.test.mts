import assert from "node:assert/strict";
import test from "node:test";
import {
  parseApiErrorResponse,
  toApiError,
} from "./error-parser.ts";

test("handles string FastAPI error details", async () => {
  const response = Response.json(
    { detail: "Incorrect username or password" },
    { status: 401 },
  );
  const error = await parseApiErrorResponse(response);

  assert.equal(error.status, 401);
  assert.equal(error.message, "Incorrect username or password");
  assert.equal(error.kind, "authentication");
});

test("extracts array-based FastAPI validation errors", async () => {
  const response = Response.json(
    {
      detail: [
        {
          loc: ["body", "password"],
          msg: "String should have at least 8 characters",
          type: "string_too_short",
        },
      ],
    },
    { status: 422 },
  );
  const error = await parseApiErrorResponse(response);

  assert.equal(error.kind, "validation");
  assert.match(error.message, /Password:/);
  assert.match(error.message, /at least 8 characters/);
  assert.deepEqual(error.fieldErrors?.Password, [
    "String should have at least 8 characters",
  ]);
});

test("uses safe generic messages for server failures", async () => {
  const response = Response.json(
    { detail: "database password leaked in stack trace" },
    { status: 500 },
  );
  const error = await parseApiErrorResponse(response);

  assert.equal(
    error.message,
    "The server encountered an unexpected problem. Please try again.",
  );
});

test("handles non-JSON responses", async () => {
  const response = new Response("<h1>Bad Gateway</h1>", {
    status: 502,
    headers: { "Content-Type": "text/html" },
  });
  const error = await parseApiErrorResponse(response);

  assert.equal(
    error.message,
    "The backend service is unavailable. Please try again.",
  );
});

test("handles network failures consistently", () => {
  const error = toApiError(new TypeError("fetch failed"));

  assert.equal(error.kind, "network");
  assert.equal(error.status, 0);
  assert.match(error.message, /Unable to reach the backend/);
});
