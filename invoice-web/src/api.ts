import type { Summary } from "./types";

export async function analyze(file: File): Promise<Summary> {
  const body = new FormData();
  body.append("file", file, file.name);

  const res = await fetch("/api/analyze", { method: "POST", body });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const j = (await res.json()) as { error?: string };
      if (j.error) message = j.error;
    } catch {
      /* not JSON: keep the status text */
    }
    throw new Error(message);
  }
  return (await res.json()) as Summary;
}
