import { useEffect, useRef, useState } from "react";
import * as pdfjsLib from "pdfjs-dist";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist/types/src/display/api";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.js?url";
import type { PageInfo, Region } from "./types";
import type { Level } from "./level";

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

export interface Box {
  id: string;
  level: Level;
  regions: Region[];
}

interface Props {
  file: File;
  pageInfo: PageInfo[];
  boxes: Box[];
  activeId: string | null;
  showAll: boolean;
  /** 1 = fit to width. */
  zoom: number;
  onBoxClick: (id: string) => void;
}

function PdfPageCanvas({ doc, pageNumber, zoom }: { doc: PDFDocumentProxy; pageNumber: number; zoom: number }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let cancelled = false;
    let task: RenderTask | null = null;
    // Debounced so dragging the zoom does not re-render on every step.
    const timer = setTimeout(async () => {
      const page = await doc.getPage(pageNumber);
      if (cancelled) return;
      const viewport = page.getViewport({ scale: Math.min(6, 2 * Math.max(1, zoom)) });
      // Draw off-screen and then swap, so the page never flashes blank.
      const off = document.createElement("canvas");
      off.width = viewport.width;
      off.height = viewport.height;
      task = page.render({ canvasContext: off.getContext("2d")!, viewport });
      try {
        await task.promise;
      } catch {
        return; // cancelled
      }
      const c = ref.current;
      if (cancelled || !c) return;
      c.width = viewport.width;
      c.height = viewport.height;
      c.getContext("2d")!.drawImage(off, 0, 0);
    }, 150);

    return () => {
      cancelled = true;
      clearTimeout(timer);
      task?.cancel();
    };
  }, [doc, pageNumber, zoom]);

  return <canvas ref={ref} className="page-fill" />;
}

export function Preview({ file, pageInfo, boxes, activeId, showAll, zoom, onBoxClick }: Props) {
  const isPdf = file.type === "application/pdf";
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Image: object URL (created in an effect so React StrictMode's double-mount stays valid).
  useEffect(() => {
    if (isPdf) return;
    const url = URL.createObjectURL(file);
    setImageUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file, isPdf]);

  // PDF: parse with PDF.js.
  useEffect(() => {
    if (!isPdf) return;
    let cancelled = false;
    let loaded: PDFDocumentProxy | null = null;
    (async () => {
      const data = new Uint8Array(await file.arrayBuffer());
      const d = await pdfjsLib.getDocument({
        data,
        // Draw glyphs as vector paths. The browser's FontFace loader rejects some embedded
        // CFF/CID fonts (e.g. Hiragino subsets), which leaves the text blank.
        disableFontFace: true,
        // CMaps for CJK fonts that use predefined encodings.
        cMapUrl: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/cmaps/",
        cMapPacked: true,
      }).promise;
      if (cancelled) {
        void d.destroy();
        return;
      }
      loaded = d;
      setDoc(d);
    })().catch((e) => setLoadError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
      void loaded?.destroy();
      setDoc(null);
    };
  }, [file, isPdf]);

  // Scroll the active field's box into the middle of the view.
  useEffect(() => {
    if (!activeId) return;
    const root = scrollRef.current;
    const el = root?.querySelector<HTMLElement>(`[data-box="${activeId}"]`);
    if (!root || !el) return;
    const rr = root.getBoundingClientRect();
    const er = el.getBoundingClientRect();
    root.scrollTo({
      top: Math.max(0, er.top - rr.top + root.scrollTop - root.clientHeight / 2),
      left: Math.max(0, er.left - rr.left + root.scrollLeft - root.clientWidth / 2),
      behavior: "smooth",
    });
  }, [activeId]);

  const pages: PageInfo[] = pageInfo.length ? pageInfo : [{ page: 1, width: 1, height: 1.414 }];

  return (
    <div className="pages" ref={scrollRef}>
      {loadError && <p className="error">PDF を表示できません: {loadError}</p>}
      {pages.map((p) => (
        <div
          key={p.page}
          className="pg"
          style={{ width: `${zoom * 100}%`, aspectRatio: `${p.width} / ${p.height}` }}
        >
          {isPdf
            ? doc && <PdfPageCanvas doc={doc} pageNumber={p.page} zoom={zoom} />
            : imageUrl && <img src={imageUrl} className="page-fill" alt="" />}
          <div className="ov">
            {boxes.flatMap((b) =>
              b.regions
                .filter((r) => r.page === p.page && r.polygon.length >= 8)
                .map((r, i) => {
                  const xs = r.polygon.filter((_, k) => k % 2 === 0);
                  const ys = r.polygon.filter((_, k) => k % 2 === 1);
                  const pad = Math.min(p.width, p.height) * 0.004;
                  const x0 = Math.min(...xs) - pad;
                  const y0 = Math.min(...ys) - pad;
                  const w = Math.max(...xs) - Math.min(...xs) + pad * 2;
                  const h = Math.max(...ys) - Math.min(...ys) + pad * 2;
                  const active = b.id === activeId;
                  return (
                    <div
                      key={`${b.id}#${i}`}
                      data-box={b.id}
                      className={`box lvl-${b.level}${active ? " active" : ""}${showAll ? " show" : ""}`}
                      style={{
                        left: `${(x0 / p.width) * 100}%`,
                        top: `${(y0 / p.height) * 100}%`,
                        width: `${(w / p.width) * 100}%`,
                        height: `${(h / p.height) * 100}%`,
                      }}
                      onClick={() => onBoxClick(b.id)}
                    />
                  );
                }),
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
