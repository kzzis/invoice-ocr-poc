import { useCallback, useState } from "react";
import { analyze } from "./api";
import { normalizeImage } from "./image";
import { CameraCapture } from "./CameraCapture";
import { UploadPicker } from "./UploadPicker";
import { Review } from "./Review";
import type { Summary } from "./types";

type Mode = "upload" | "camera";
type Status = "idle" | "analyzing" | "error";

export default function App() {
  const [mode, setMode] = useState<Mode>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [elapsedMs, setElapsedMs] = useState<number | null>(null);
  const [runId, setRunId] = useState(0);

  const handle = useCallback(async (picked: File) => {
    setStatus("analyzing");
    setError("");
    setSummary(null);
    const prepared = await normalizeImage(picked);
    setFile(prepared);
    const t0 = performance.now();
    try {
      const s = await analyze(prepared);
      setElapsedMs(Math.round(performance.now() - t0));
      setSummary(s);
      setRunId((n) => n + 1);
      setStatus("idle");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus("error");
    }
  }, []);

  const reset = () => {
    setFile(null);
    setSummary(null);
    setError("");
    setStatus("idle");
  };

  const showResult = file && summary;

  return (
    <div className="app">
      <header className="app-head">
        <h1>請求書OCR 検証</h1>
        <span className="sub">Azure AI Document Intelligence (prebuilt-invoice)</span>
      </header>

      {showResult ? (
        <Review key={runId} file={file} summary={summary} elapsedMs={elapsedMs} onReset={reset} />
      ) : (
        <main className="start">
          <div className="tabs" role="tablist">
            <button role="tab" aria-selected={mode === "upload"} className={mode === "upload" ? "on" : ""} onClick={() => setMode("upload")}>
              ファイルをアップロード
            </button>
            <button role="tab" aria-selected={mode === "camera"} className={mode === "camera" ? "on" : ""} onClick={() => setMode("camera")}>
              カメラで撮影
            </button>
          </div>

          <div className="card">
            {mode === "upload" ? (
              <UploadPicker onPick={handle} disabled={status === "analyzing"} />
            ) : (
              <CameraCapture onCapture={handle} disabled={status === "analyzing"} />
            )}

            {status === "analyzing" && <p className="busy">解析中… (数秒かかります)</p>}
            {status === "error" && (
              <p className="error">
                解析に失敗しました: {error}
              </p>
            )}
          </div>

          <p className="note">
            送信した画像は、解析のために Azure に送られます。このアプリ側では保存しません。
            実在の請求書を使うときは、個人情報・取引情報の扱いに注意してください。
          </p>
        </main>
      )}
    </div>
  );
}
