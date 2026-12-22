import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        asm: {
          ink: "var(--asm-ink)",
          navy: "var(--asm-navy)",
          blue: "var(--asm-blue)",
          cyan: "var(--asm-cyan)",
          mist: "var(--asm-mist)",
          paper: "var(--asm-paper)",
          line: "var(--asm-line)",
          muted: "var(--asm-muted)",
          ok: "var(--asm-ok)",
          warn: "var(--asm-warn)",
          err: "var(--asm-err)",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
    },
  },
} satisfies Config;
