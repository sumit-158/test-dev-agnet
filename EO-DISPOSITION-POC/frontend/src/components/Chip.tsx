import { AlertTriangle, CheckCircle2, Circle, XCircle } from "lucide-react";
import type { ReactNode } from "react";

type Tone = "ok" | "warn" | "err" | "mute";

interface ChipProps {
  tone: Tone;
  children: ReactNode;
}

const TONES = {
  ok: { Icon: CheckCircle2, className: "chip-ok" },
  warn: { Icon: AlertTriangle, className: "chip-warn" },
  err: { Icon: XCircle, className: "chip-err" },
  mute: { Icon: Circle, className: "chip-mute" },
} satisfies Record<Tone, unknown>;

/** A status label: always an icon and a text, so that colour is never the only signal. */
export function Chip({ tone, children }: ChipProps) {
  const { Icon, className } = TONES[tone];
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 text-xs font-medium leading-5 text-asm-ink ${className}`}
    >
      <Icon size={12} aria-hidden="true" />
      {children}
    </span>
  );
}
