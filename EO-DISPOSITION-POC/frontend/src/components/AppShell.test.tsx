import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import { ApiError, getJson } from "../api";
import { App } from "../App";
import type { Me } from "../types";
import { Chip } from "./Chip";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  getJson: vi.fn(),
}));

const getJsonMock = vi.mocked(getJson);

const USER_ME: Me = {
  email: "me.test@example.com",
  roles: ["ME"],
  can_decide: true,
  can_see_prices: false,
};

const NO_ROLE_DETAIL =
  "You do not have access to this app. Ask the app owner to add you to a role group.";

/** Answer only the call for the user; the requests of the page behind it stay open. */
function mockMe(answer: () => Promise<Me>) {
  getJsonMock.mockImplementation((path) =>
    path === "/api/me" ? answer() : new Promise(() => {}),
  );
}

beforeEach(() => {
  getJsonMock.mockReset();
  window.history.replaceState(null, "", "/");
});

test("AppShell: shows tabs and email", async () => {
  mockMe(async () => USER_ME);
  render(<App />);

  expect(await screen.findByText("me.test@example.com")).toBeTruthy();
  const tabs: HTMLElement[] = within(screen.getByRole("navigation")).getAllByRole("link");
  expect(tabs.map((tab) => [tab.textContent, tab.getAttribute("href")])).toEqual([
    ["Worklist", "/"],
    ["Progress", "/progress"],
  ]);
  expect(screen.getByText("ASM")).toBeTruthy();
  expect(screen.getByText("Risk inventory disposition")).toBeTruthy();
  expect(getJsonMock).toHaveBeenCalledWith("/api/me");
});

test("App: access denied", async () => {
  getJsonMock.mockRejectedValue(new ApiError(403, NO_ROLE_DETAIL));
  render(<App />);

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.getByText(NO_ROLE_DETAIL)).toBeTruthy();
  expect(screen.queryByRole("navigation")).toBeNull();
});

test("Chip: icon and text", () => {
  const { container } = render(<Chip tone="err">Failed</Chip>);

  expect(container.querySelectorAll("svg")).toHaveLength(1);
  expect(screen.getByText("Failed")).toBeTruthy();
});

test("edge: a user who is not signed in sees the detail of the 401", async () => {
  getJsonMock.mockRejectedValue(new ApiError(401, "Sign in to open this app."));
  render(<App />);

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.getByText("Sign in to open this app.")).toBeTruthy();
});

test("edge: grey bars show while the user is loading", () => {
  getJsonMock.mockReturnValue(new Promise(() => {}));
  render(<App />);

  expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
  expect(screen.queryByRole("navigation")).toBeNull();
});

test("edge: another error offers a retry that repeats the call", async () => {
  const answer = vi.fn<() => Promise<Me>>();
  answer.mockRejectedValueOnce(new ApiError(503, "The data could not be read. Try again."));
  answer.mockResolvedValueOnce(USER_ME);
  mockMe(answer);
  render(<App />);

  expect(await screen.findByText("The data could not be read. Try again.")).toBeTruthy();
  expect(screen.queryByText("No access")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));

  expect(await screen.findByText("me.test@example.com")).toBeTruthy();
  expect(screen.queryByText("The data could not be read. Try again.")).toBeNull();
  expect(getJsonMock.mock.calls.filter(([path]) => path === "/api/me")).toHaveLength(2);
});

test("edge: only the open tab is marked as the current page", async () => {
  mockMe(async () => USER_ME);
  render(<App />);

  const worklist: HTMLElement = await screen.findByRole("link", { name: "Worklist" });
  const progress: HTMLElement = screen.getByRole("link", { name: "Progress" });
  expect(worklist.getAttribute("aria-current")).toBe("page");
  expect(progress.getAttribute("aria-current")).toBeNull();

  fireEvent.click(progress);
  expect(worklist.getAttribute("aria-current")).toBeNull();
  expect(progress.getAttribute("aria-current")).toBe("page");
  expect(
    within(screen.getByRole("main")).getByRole("heading", { name: "Review progress" }),
  ).toBeTruthy();
});

test("edge: a part address opens the part review", async () => {
  window.history.replaceState(null, "", "/parts/8200/1300-337-01");
  mockMe(async () => USER_ME);
  render(<App />);

  await screen.findByText("me.test@example.com");
  expect(getJsonMock).toHaveBeenCalledWith("/api/parts/8200/1300-337-01");
});

test("edge: a long email is cut and keeps its full text in the title", async () => {
  const email = `${"a".repeat(48)}@example.com`;
  mockMe(async () => ({ ...USER_ME, email }));
  render(<App />);

  const label: HTMLElement = await screen.findByText(email);
  expect(email).toHaveLength(60);
  expect(label.getAttribute("title")).toBe(email);
  expect(label.className).toContain("truncate");
});
