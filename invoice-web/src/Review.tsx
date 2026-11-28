import { useEffect, useMemo, useRef, useState } from "react";
import type { Cell, Invoice, Row, Summary } from "./types";
import { Preview, type Box } from "./Preview";
import { LEVEL_ICON, LEVEL_ORDER, LEVEL_TEXT, levelOf, type Level } from "./level";
import { EXPECTED, ITEM_COLS, LABELS, TAX_COLS, type Cols } from "./constants";

interface Props {
  file: File;
  summary: Summary;
  elapsedMs: number | null;
  onReset: () => void;
}

export function Review(props: Props) {
  const inv = props.summary.invoices[0];
  if (!inv) {
    return (
      <div className="card">
        <p className="error">請求書として認識できませんでした。向きや明るさを変えて、もう一度試してください。</p>
        <button className="btn" onClick={props.onReset}>やり直す</button>
      </div>
    );
  }
  return <ReviewBody {...props} inv={inv} />;
}

function ReviewBody({ file, summary, inv, elapsedMs, onReset }: Props & { inv: Invoice }) {
  const [hi, setHi] = useState(0.9);
  const [lo, setLo] = useState(0.7);
  const [values, setValues] = useState<Record<string, string>>({});
  const [activeId, setActiveId] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(true);
  const [onlyIssues, setOnlyIssues] = useState(false);
  const [zoom, setZoom] = useState(1);
  const inputRefs = useRef<Record<string, HTMLInputElement | null>>({});
  const previewWrap = useRef<HTMLDivElement>(null);

  const clampZoom = (z: number) => Math.min(3, Math.max(0.5, z));

  // Ctrl/Cmd + wheel (and trackpad pinch, which arrives as ctrl+wheel) zooms the document.
  useEffect(() => {
    const el = previewWrap.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!(e.ctrlKey || e.metaKey)) return;
      e.preventDefault();
      const step = Math.max(-0.25, Math.min(0.25, -e.deltaY * 0.01));
      setZoom((z) => clampZoom(z * Math.exp(step)));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  const headerKeys = useMemo(
    () => [...EXPECTED, ...Object.keys(inv.header).filter((k) => !EXPECTED.includes(k))],
    [inv],
  );

  // id -> original cell. ids: h:<Field>, i:<row>:<col> (items), t:<row>:<col> (tax details)
  const entries = useMemo(() => {
    const m = new Map<string, Cell | undefined>();
    headerKeys.forEach((k) => m.set(`h:${k}`, inv.header[k]));
    inv.items.forEach((row, i) => ITEM_COLS.forEach(([k]) => m.set(`i:${i}:${k}`, row[k])));
    inv.tax_details.forEach((row, i) => TAX_COLS.forEach(([k]) => m.set(`t:${i}:${k}`, row[k])));
    return m;
  }, [inv, headerKeys]);

  const levelById = new Map<string, Level>();
  entries.forEach((cell, id) => {
    const orig = cell?.value ?? "";
    levelById.set(id, levelOf(cell?.confidence, (values[id] ?? orig) !== orig, hi, lo));
  });

  const boxes: Box[] = [];
  entries.forEach((cell, id) => {
    if (cell?.regions?.length) boxes.push({ id, level: levelById.get(id)!, regions: cell.regions });
  });

  const counts = new Map<Level, number>();
  levelById.forEach((l) => counts.set(l, (counts.get(l) ?? 0) + 1));

  const worst = (ids: string[]): Level => {
    const ls = ids.map((id) => levelById.get(id)!);
    return LEVEL_ORDER.find((l) => ls.includes(l)) ?? "ok";
  };
  const hidden = (l: Level) => onlyIssues && (l === "ok" || l === "edited");

  // A function (not a component) so the input keeps focus across re-renders.
  const renderField = (id: string, compact = false) => {
    const cell = entries.get(id);
    const orig = cell?.value ?? "";
    const level = levelById.get(id)!;
    return (
      <>
        <input
          ref={(el) => {
            inputRefs.current[id] = el;
          }}
          className={`val lvl-${level}`}
          value={values[id] ?? orig}
          onChange={(e) => setValues((v) => ({ ...v, [id]: e.target.value }))}
          onFocus={() => setActiveId(id)}
        />
        <span className={`badge lvl-${level}`} title={LEVEL_TEXT[level]}>
          {cell?.confidence != null ? `${cell.confidence.toFixed(2)} ` : ""}
          {LEVEL_ICON[level]}
          {compact ? "" : ` ${LEVEL_TEXT[level]}`}
        </span>
      </>
    );
  };

  const renderTable = (title: string, prefix: string, rows: Row[], cols: Cols, empty: string) => (
    <section className="card">
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p className="note">{empty}</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th>
              {cols.map(([k, label]) => (
                <th key={k}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((_, i) => {
              const ids = cols.map(([k]) => `${prefix}:${i}:${k}`);
              return (
                <tr key={i} data-hide={hidden(worst(ids))}>
                  <td>{i + 1}</td>
                  {ids.map((id) => (
                    <td key={id}>{renderField(id, true)}</td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );

  return (
    <div className="review">
      <div className="pane pdf">
        <div className="pane-head">
          <span className="fname">
            {file.name} ({summary.pages}ページ{elapsedMs != null ? ` / ${(elapsedMs / 1000).toFixed(1)}秒` : ""})
          </span>
          <span className="zoom">
            <button onClick={() => setZoom((z) => clampZoom(z / 1.25))} title="縮小 (Ctrl/Cmd+ホイール)">−</button>
            <span className="zval">{Math.round(zoom * 100)}%</span>
            <button onClick={() => setZoom((z) => clampZoom(z * 1.25))} title="拡大 (Ctrl/Cmd+ホイール)">+</button>
            <button onClick={() => setZoom(1)} title="幅に合わせる">幅</button>
          </span>
          <label className="legend">
            <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> 全項目の枠を表示
          </label>
        </div>
        <div className="preview-wrap" ref={previewWrap}>
          <Preview
            file={file}
            pageInfo={summary.page_info}
            boxes={boxes}
            activeId={activeId}
            showAll={showAll}
            zoom={zoom}
            onBoxClick={(id) => inputRefs.current[id]?.focus()}
          />
        </div>
      </div>

      <div className="pane form">
        <div className="toolbar">
          <div className="chips">
            {LEVEL_ORDER.filter((l) => counts.get(l)).map((l) => (
              <span key={l} className={`chip lvl-${l}`}>
                {LEVEL_ICON[l]} {LEVEL_TEXT[l]} {counts.get(l)}
              </span>
            ))}
          </div>
          <div className="thr">
            <span>OK ≥</span>
            <input type="number" min={0} max={1} step={0.01} value={hi} onChange={(e) => setHi(parseFloat(e.target.value) || 0)} />
            <span>要確認 ≥</span>
            <input type="number" min={0} max={1} step={0.01} value={lo} onChange={(e) => setLo(parseFloat(e.target.value) || 0)} />
          </div>
          <label className="legend">
            <input type="checkbox" checked={onlyIssues} onChange={(e) => setOnlyIssues(e.target.checked)} /> 要確認・要修正・未検出だけ表示
          </label>
          <button className="btn small" onClick={onReset}>別の請求書を読み込む</button>
        </div>

        <div className="content">
          <section className="card">
            <h3>
              基本情報 (文書全体の信頼度 {inv.doc_confidence != null ? inv.doc_confidence.toFixed(2) : "-"})
            </h3>
            {headerKeys.map((k) => {
              const id = `h:${k}`;
              return (
                <div key={id} className="row" data-hide={hidden(levelById.get(id)!)}>
                  <label>{LABELS[k] ?? k}</label>
                  {renderField(id)}
                </div>
              );
            })}
          </section>

          {renderTable("明細", "i", inv.items, ITEM_COLS, "明細が抽出されませんでした。")}
          {renderTable(
            "税率別内訳 (TaxDetails)",
            "t",
            inv.tax_details,
            TAX_COLS,
            "モデルから返されませんでした。OCR テキストからの補完が必要です。",
          )}

          <p className="note">
            項目をクリックすると、左の書類上の該当箇所が強調されます (枠をクリックしても移動します)。
            色は信頼度の閾値で決まり、値を書き換えると「修正済」(青) になります。
            信頼度は正解の確率ではなく、モデルの自信度です。
          </p>
        </div>
      </div>
    </div>
  );
}
