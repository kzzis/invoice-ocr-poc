import { useEffect, useRef, useState } from "react";

interface Props {
  onCapture: (file: File) => void;
  disabled?: boolean;
}

/** Live camera preview (getUserMedia) with a shutter button. Needs HTTPS or localhost. */
export function CameraCapture({ onCapture, disabled }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;

    if (!navigator.mediaDevices?.getUserMedia) {
      setError(
        window.isSecureContext
          ? "このブラウザはカメラに対応していません。"
          : "カメラは HTTPS (または localhost) でのみ使えます。スマホでは「ファイル」タブの「カメラアプリで撮影」を使うか、HTTPS=1 で起動してください。",
      );
      return;
    }

    navigator.mediaDevices
      .getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        const v = videoRef.current;
        if (v) {
          v.srcObject = stream;
          v.play().catch(() => undefined);
        }
      })
      .catch((e: unknown) => {
        const name = e instanceof DOMException ? e.name : "";
        setError(
          name === "NotAllowedError"
            ? "カメラの使用が許可されていません。ブラウザの設定で許可してください。"
            : name === "NotFoundError"
              ? "カメラが見つかりません。"
              : "カメラを起動できませんでした。",
        );
      });

    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    };
  }, []);

  const shoot = () => {
    const v = videoRef.current;
    if (!v || !v.videoWidth) return;
    const c = document.createElement("canvas");
    c.width = v.videoWidth;
    c.height = v.videoHeight;
    c.getContext("2d")!.drawImage(v, 0, 0);
    c.toBlob(
      (b) => {
        if (b) onCapture(new File([b], `capture-${Date.now()}.jpg`, { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92,
    );
  };

  if (error) {
    return <p className="error">{error}</p>;
  }

  return (
    <div className="camera">
      <div className="camera-view">
        <video
          ref={videoRef}
          playsInline
          muted
          onLoadedMetadata={() => setReady(true)}
        />
        <div className="camera-guide" aria-hidden="true" />
      </div>
      <p className="note">請求書全体が枠に収まるように、まっすぐ・明るい場所で撮影してください。</p>
      <button className="btn primary" onClick={shoot} disabled={!ready || disabled}>
        📷 撮影して解析
      </button>
    </div>
  );
}
