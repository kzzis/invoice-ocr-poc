import { useState } from "react";

interface Props {
  onPick: (file: File) => void;
  disabled?: boolean;
}

export function UploadPicker({ onPick, disabled }: Props) {
  const [drag, setDrag] = useState(false);

  const pick = (files: FileList | null) => {
    const f = files?.[0];
    if (f && !disabled) onPick(f);
  };

  return (
    <div
      className={`drop${drag ? " drag" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        pick(e.dataTransfer.files);
      }}
    >
      <p>請求書の画像または PDF をここにドラッグ&ドロップ</p>
      <div className="drop-actions">
        <label className="btn primary">
          <input
            type="file"
            hidden
            accept="image/*,application/pdf"
            disabled={disabled}
            onChange={(e) => {
              pick(e.target.files);
              e.target.value = "";
            }}
          />
          ファイルを選ぶ
        </label>
        {/* On phones this opens the camera app directly. */}
        <label className="btn">
          <input
            type="file"
            hidden
            accept="image/*"
            capture="environment"
            disabled={disabled}
            onChange={(e) => {
              pick(e.target.files);
              e.target.value = "";
            }}
          />
          カメラアプリで撮影 (スマホ)
        </label>
      </div>
      <p className="note">対応形式: PDF / JPEG / PNG / BMP / TIFF / HEIF (10MB まで)</p>
    </div>
  );
}
