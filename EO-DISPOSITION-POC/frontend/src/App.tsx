import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { type ApiError, getJson } from "./api";
import { AccessDenied } from "./components/AccessDenied";
import { AppShell } from "./components/AppShell";
import { Skeleton } from "./components/Skeleton";
import { PartReviewPage } from "./pages/PartReviewPage";
import { WorklistPage } from "./pages/WorklistPage";
import type { Me } from "./types";

type UserState =
  | { step: "loading" }
  | { step: "ready"; me: Me }
  | { step: "failed"; error: ApiError };

// Opts in to the behaviour of react-router 7, which also keeps its upgrade warnings out of the log.
const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true };

function Placeholder({ title }: { title: string }) {
  return <h1 className="text-2xl font-semibold">{title}</h1>;
}

/** Entry of the app: finds out who the user is, then shows the screens or the reason why not. */
export function App() {
  const [attempt, setAttempt] = useState(0);
  const [user, setUser] = useState<UserState>({ step: "loading" });

  useEffect(() => {
    let isCurrent = true;
    const show = (next: UserState) => {
      if (isCurrent) setUser(next);
    };
    show({ step: "loading" });
    getJson<Me>("/api/me").then(
      (me) => show({ step: "ready", me }),
      (error: ApiError) => show({ step: "failed", error }),
    );
    return () => {
      isCurrent = false;
    };
  }, [attempt]);

  if (user.step === "loading") {
    return (
      <div className="p-8">
        <Skeleton rows={4} />
      </div>
    );
  }

  if (user.step === "failed") {
    const { status, detail } = user.error;
    if (status === 401 || status === 403) return <AccessDenied message={detail} />;
    return (
      <div role="alert" className="p-8">
        <p className="mb-4">{detail}</p>
        <button
          type="button"
          className="h-11 rounded-lg bg-asm-blue px-4 font-medium text-white hover:bg-asm-navy"
          onClick={() => setAttempt(attempt + 1)}
        >
          Try again
        </button>
      </div>
    );
  }

  return (
    <BrowserRouter future={ROUTER_FUTURE}>
      <AppShell me={user.me}>
        <Routes>
          <Route path="/" element={<WorklistPage />} />
          <Route path="/parts/:plant/:material" element={<PartReviewPage me={user.me} />} />
          <Route path="/progress" element={<Placeholder title="Progress" />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}
