import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import type { Me } from "../types";

export const HEADER_HEIGHT_PX = 56;

const TABS = [
  { path: "/", label: "Worklist" },
  { path: "/progress", label: "Progress" },
];

interface AppShellProps {
  me: Me;
  children: ReactNode;
}

/** The layout of every screen: header with the tabs and the user, then the page. */
export function AppShell({ me, children }: AppShellProps) {
  return (
    <>
      <header
        className="flex items-center gap-6 bg-asm-navy px-8 text-white"
        style={{ height: HEADER_HEIGHT_PX }}
      >
        <span className="text-xl font-semibold">ASM</span>
        <span className="whitespace-nowrap text-base font-semibold">
          Risk inventory disposition
        </span>
        <nav aria-label="Main" className="flex gap-2">
          {TABS.map(({ path, label }) => (
            // NavLink sets aria-current="page" on the open tab.
            <NavLink
              key={path}
              to={path}
              end
              className="flex h-11 items-center border-y-[3px] border-transparent px-4 font-medium hover:border-b-white aria-[current=page]:border-b-asm-cyan"
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <span className="ml-auto max-w-xs truncate" title={me.email}>
          {me.email}
        </span>
      </header>
      <main className="px-8 py-6">{children}</main>
    </>
  );
}
