// The only place that calls the backend. Every failure is an ApiError with a text for the user.

const REQUEST_FAILED = "The request failed. Try again.";
const NO_CONNECTION = "No connection. Check your network and try again.";

export class ApiError extends Error {
  /** HTTP status, or 0 when the server could not be reached. */
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function readDetail(response: Response): Promise<string> {
  const body: { detail?: unknown } | null = await response.json().catch(() => null);
  const detail = body?.detail;
  // FastAPI sends a list, not a text, when a request does not match its schema.
  return typeof detail === "string" ? detail : REQUEST_FAILED;
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, NO_CONNECTION);
  }
  if (!response.ok) throw new ApiError(response.status, await readDetail(response));
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(response.status, REQUEST_FAILED);
  }
}

export async function getJson<T>(path: string): Promise<T> {
  return request<T>(path, { headers: { Accept: "application/json" } });
}

export async function postJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
