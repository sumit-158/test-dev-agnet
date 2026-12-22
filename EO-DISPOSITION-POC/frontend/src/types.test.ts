import { afterEach, describe, expect, test, vi } from "vitest";

import { ApiError, getJson, postJson } from "./api";
import { formatDate, formatEur, formatMonth, formatQty } from "./types";

test("types: formats", () => {
  expect(formatEur(676411.45)).toBe("EUR 676,411");
  expect(formatDate("2026-04-30")).toBe("30 Apr 2026");
  expect(formatMonth("2025-01-01")).toBe("Jan 2025");
  expect(formatQty(7)).toBe("7");
  expect(formatQty(5.055)).toBe("5.055");
  expect(formatEur(null)).toBe("n/a");
  expect(formatQty(null)).toBe("n/a");
  expect(formatDate(null)).toBe("n/a");
  expect(formatMonth(null)).toBe("n/a");
});

test.each([
  [0, "EUR 0"],
  [0.5, "EUR 1"],
  [2.5, "EUR 3"],
  [999.5, "EUR 1,000"],
  [-0.4, "EUR 0"],
  [-0.5, "EUR -1"],
  [-2.5, "EUR -3"],
  [-676411.45, "EUR -676,411"],
  [43456747, "EUR 43,456,747"],
])("edge: formatEur rounds %s half away from zero", (value, expected) => {
  expect(formatEur(value)).toBe(expected);
});

test.each([
  [0, "0"],
  [-0, "0"],
  [-3.5, "-3.5"],
  [0.1 + 0.2, "0.3"],
  [12345.678, "12,345.678"],
])("edge: formatQty shows %s without noise", (value, expected) => {
  expect(formatQty(value)).toBe(expected);
});

test("edge: dates keep the day of the ISO text", () => {
  expect(formatDate("2026-05-01")).toBe("1 May 2026");
  expect(formatDate("2026-12-31T23:30:00Z")).toBe("31 Dec 2026");
  expect(formatDate("2026-01-01T00:30:00+08:00")).toBe("1 Jan 2026");
  expect(formatMonth("2026-01-01T00:00:00Z")).toBe("Jan 2026");
});

test("edge: a text that is no ISO date is shown as it is", () => {
  expect(formatDate("2026-13-01")).toBe("2026-13-01");
  expect(formatMonth("unknown")).toBe("unknown");
});

describe("API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  function stubFetch(response: Response | Error) {
    const fetchMock = vi.fn(async (_path: string, _init: RequestInit) => {
      if (response instanceof Error) throw response;
      return response;
    });
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  }

  async function catchError(call: Promise<unknown>): Promise<ApiError> {
    const error = await call.then(
      () => undefined,
      (reason: unknown) => reason,
    );
    expect(error).toBeInstanceOf(ApiError);
    return error as ApiError;
  }

  test("edge: getJson asks for JSON and returns the body", async () => {
    const fetchMock = stubFetch(Response.json({ parts_total: 963 }));
    expect(await getJson<{ parts_total: number }>("/api/x")).toEqual({ parts_total: 963 });
    expect(fetchMock).toHaveBeenCalledWith("/api/x", { headers: { Accept: "application/json" } });
  });

  test("edge: postJson sends the body as JSON", async () => {
    const fetchMock = stubFetch(Response.json({ decision_id: "d-1" }, { status: 201 }));
    expect(await postJson("/api/x", { comment: "ok" })).toEqual({ decision_id: "d-1" });
    expect(fetchMock).toHaveBeenCalledWith("/api/x", {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: '{"comment":"ok"}',
    });
  });

  test("edge: a failed request carries the status and the detail", async () => {
    stubFetch(Response.json({ detail: "The recommendation changed." }, { status: 409 }));
    const error = await catchError(postJson("/api/x", {}));
    expect(error.status).toBe(409);
    expect(error.detail).toBe("The recommendation changed.");
    expect(error.message).toBe("The recommendation changed.");
  });

  test.each([
    ["no detail", () => Response.json({}, { status: 500 })],
    ["a null body", () => Response.json(null, { status: 500 })],
    ["an HTML body", () => new Response("<h1>Bad gateway</h1>", { status: 502 })],
    // FastAPI answers its own 422 with a list, which React cannot show as text.
    ["a list as detail", () => Response.json({ detail: [{ msg: "x" }] }, { status: 422 })],
  ])("edge: a failed request with %s gets the standard message", async (_case, build) => {
    const response = build();
    stubFetch(response);
    const error = await catchError(getJson("/api/x"));
    expect(error.status).toBe(response.status);
    expect(error.detail).toBe("The request failed. Try again.");
  });

  test("edge: a success without a JSON body is an ApiError too", async () => {
    stubFetch(new Response("<html></html>", { status: 200 }));
    const error = await catchError(getJson("/api/x"));
    expect(error.status).toBe(200);
    expect(error.detail).toBe("The request failed. Try again.");
  });

  test.each([
    ["getJson", () => getJson("/api/x")],
    ["postJson", () => postJson("/api/x", {})],
  ])("edge: %s without a network", async (_name, call) => {
    stubFetch(new TypeError("Failed to fetch"));
    const error = await catchError(call());
    expect(error.status).toBe(0);
    expect(error.detail).toBe("No connection. Check your network and try again.");
  });
});
