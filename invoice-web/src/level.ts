export type Level = "ok" | "warn" | "bad" | "missing" | "edited";

export const LEVEL_TEXT: Record<Level, string> = {
  ok: "OK",
  warn: "要確認",
  bad: "要修正",
  missing: "未検出",
  edited: "修正済",
};

export const LEVEL_ICON: Record<Level, string> = {
  ok: "✓",
  warn: "!",
  bad: "✕",
  missing: "–",
  edited: "✎",
};

/** Worst first: used for the chip order and for the "worst level in a row". */
export const LEVEL_ORDER: Level[] = ["bad", "missing", "warn", "ok", "edited"];

export function levelOf(
  confidence: number | null | undefined,
  edited: boolean,
  hi: number,
  lo: number,
): Level {
  if (edited) return "edited";
  if (confidence == null) return "missing";
  return confidence >= hi ? "ok" : confidence >= lo ? "warn" : "bad";
}
