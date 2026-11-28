"""Build a review page (PDF preview + confidence-colored form + highlights).

Usage:
    python build_review.py samples/sample_invoice.json [more.json ...]

For samples/foo.json this writes samples/foo.review.html. It also reads
samples/foo.raw.json (written by analyze_invoice.py) to get each field's
position on the page. The PDF/image named in the JSON ("file") must sit in the
same directory. Standard library only; the page loads PDF.js from cdnjs.
"""
import base64
import json
import sys
from pathlib import Path
from urllib.parse import quote

TEMPLATE = r'''<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>請求書OCR 確認画面</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js"></script>
<style>
:root{
  --bg:#f3f4f7;--panel:#fff;--text:#1d2330;--muted:#6b7280;--line:#d6dae2;
  --ok:#1a7f4b;--ok-bg:#e6f4ec;
  --warn:#8a5a00;--warn-bg:#fff2cc;
  --bad:#c62828;--bad-bg:#fde8e8;
  --miss:#6b7280;--miss-bg:#eceef2;
  --edit:#1d5fd1;--edit-bg:#e6effd;
}
:root{color-scheme:light}   /* always light, regardless of the OS setting */
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"Hiragino Sans","Noto Sans JP",sans-serif}
.app{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);height:100vh}
.pane{overflow:auto;min-width:0}
.pdf{background:var(--panel);border-right:1px solid var(--line);display:flex;flex-direction:column;overflow:hidden}
.pdf h2{margin:0;padding:10px 16px;font-size:13px;font-weight:600;border-bottom:1px solid var(--line);
  display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.pages{flex:1;overflow:auto;padding:12px;background:var(--bg);min-height:0}
.pages{--zoom:1}
.pg{position:relative;margin:0 auto 12px;background:#fff;width:calc(var(--zoom) * 100%);box-shadow:0 1px 6px rgba(0,0,0,.25)}
.zoom{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:400}
.zoom button{min-width:28px;padding:2px 8px;border:1px solid var(--line);border-radius:6px;
  background:var(--bg);color:var(--text);font:inherit;cursor:pointer}
.zoom button:hover{border-color:var(--edit)}
#zval{min-width:44px;text-align:center}
.pg canvas,.pg img{position:absolute;inset:0;width:100%;height:100%;display:block}
.pages iframe{width:100%;height:100%;min-height:60vh;border:0}
.box{position:absolute;display:none;border:1.5px solid var(--c);
  background:color-mix(in srgb,var(--c) 16%,transparent);border-radius:2px;cursor:pointer}
.show-all .box{display:block}
.box.active{display:block;border-width:3px;background:color-mix(in srgb,var(--c) 30%,transparent);
  z-index:1;box-shadow:0 0 0 2px #fff}
.toolbar{position:sticky;top:0;z-index:2;background:var(--panel);border-bottom:1px solid var(--line);
  padding:10px 16px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{padding:2px 10px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid}
.thr{display:flex;gap:10px;align-items:center;font-size:12px;color:var(--muted)}
.thr input[type=number]{width:64px;padding:3px 6px;border:1px solid var(--line);border-radius:6px;
  background:var(--bg);color:var(--text)}
.content{padding:16px;display:flex;flex-direction:column;gap:20px}
section{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
section h3{margin:0 0 10px;font-size:13px;color:var(--muted);font-weight:600}
.row{display:grid;grid-template-columns:96px minmax(0,1fr) auto;gap:8px 10px;align-items:center;padding:4px 0}
.row label{font-size:12px;color:var(--muted)}
input.val{width:100%;padding:8px 10px;border:2px solid var(--line);border-radius:6px;
  background:#fff;color:#1d2330;color-scheme:light;font:inherit}
input.val:focus{outline:2px solid var(--edit);outline-offset:1px}
.badge{font-size:11px;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap;border:1px solid}
/* --c/--cb follow the theme; --ic/--ib are fixed light colors used only by the input boxes. */
[data-level=ok]{--c:var(--ok);--cb:var(--ok-bg);--ic:#1a7f4b;--ib:#e6f4ec}
[data-level=warn]{--c:var(--warn);--cb:var(--warn-bg);--ic:#8a5a00;--ib:#fff2cc}
[data-level=bad]{--c:var(--bad);--cb:var(--bad-bg);--ic:#c62828;--ib:#fde8e8}
[data-level=missing]{--c:var(--miss);--cb:var(--miss-bg);--ic:#6b7280;--ib:#eceef2}
[data-level=edited]{--c:var(--edit);--cb:var(--edit-bg);--ic:#1d5fd1;--ib:#e6effd}
input.val[data-level]{border-color:var(--ic);background:var(--ib)}
.badge[data-level],.chip[data-level]{color:var(--c);background:var(--cb);border-color:var(--c)}
table{width:100%;border-collapse:separate;border-spacing:0 4px}
th{font-size:11px;color:var(--muted);text-align:left;font-weight:600;padding:0 4px}
td{padding:0 4px;vertical-align:top}
td .badge{display:inline-block;margin-top:2px;font-size:10px;padding:0 6px}
.note{font-size:12px;color:var(--muted);margin:6px 0 0}
.only-issues [data-row][data-level=ok],.only-issues [data-row][data-level=edited]{display:none}
.legend{font-size:12px;color:var(--muted);font-weight:400}
@media (max-width:900px){
  .app{grid-template-columns:1fr;height:auto}
  .pdf{border-right:0;border-bottom:1px solid var(--line)}
  .pages{height:70vh;flex:none}
  .row{grid-template-columns:1fr}
}
</style>
</head>
<body>
<div class="app show-all" id="app">
  <div class="pane pdf">
    <h2><span id="fname"></span>
      <span class="zoom">
        <button id="zout" title="縮小 (Ctrl/Cmd+ホイール)">−</button>
        <span id="zval">100%</span>
        <button id="zin" title="拡大 (Ctrl/Cmd+ホイール)">+</button>
        <button id="zfit" title="幅に合わせる">幅</button>
      </span>
      <label class="legend"><input type="checkbox" id="showall" checked> 全項目の枠を表示</label></h2>
    <div class="pages" id="pages"></div>
  </div>
  <div class="pane">
    <div class="toolbar">
      <div class="chips" id="chips"></div>
      <div class="thr">
        <span>OK ≥</span><input type="number" id="hi" min="0" max="1" step="0.01" value="0.90">
        <span>要確認 ≥</span><input type="number" id="lo" min="0" max="1" step="0.01" value="0.70">
      </div>
      <label class="legend"><input type="checkbox" id="only"> 要確認・要修正・未検出だけ表示</label>
    </div>
    <div class="content" id="content"></div>
  </div>
</div>
<script>
const DATA = __DATA__;
const LABELS = {VendorName:"発行元",VendorAddress:"発行元住所",VendorTaxId:"登録番号",
  CustomerName:"宛先",CustomerTaxId:"宛先の登録番号",InvoiceId:"請求書番号",InvoiceDate:"請求日",
  DueDate:"支払期限",SubTotal:"小計",TotalTax:"税額",InvoiceTotal:"合計",AmountDue:"請求額",
  PurchaseOrder:"発注番号",PaymentTerm:"支払条件"};
const EXPECTED = ["VendorName","VendorAddress","VendorTaxId","CustomerName","InvoiceId",
  "InvoiceDate","DueDate","SubTotal","TotalTax","InvoiceTotal"];
const ITEM_COLS = [["Description","品目"],["Quantity","数量"],["Unit","単位"],["UnitPrice","単価"],["Amount","金額"]];
const TAX_COLS = [["Description","内訳"],["Rate","税率"],["NetAmount","税抜"],["Amount","税額"]];
const ICON = {ok:"✓",warn:"!",bad:"✕",missing:"–",edited:"✎"};
const TEXT = {ok:"OK",warn:"要確認",bad:"要修正",missing:"未検出",edited:"修正済"};
const PRIORITY = ["bad","missing","warn","ok","edited"];
const PDFJS_BASE = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/";

const fields = [];
const rows = [];
const overlays = {};   // page number -> overlay element
const canvases = {};   // page number -> canvas (PDF only)
let hi = 0.90, lo = 0.70;
let activeField = null;
let zoom = 1, zoomTimer = null, pdfDoc = null, renderToken = 0;

function el(tag, cls, text){
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

// ---------- page preview + highlight boxes ----------
function bbox(poly){
  const xs = poly.filter((_, i) => i % 2 === 0), ys = poly.filter((_, i) => i % 2 === 1);
  return {x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys)};
}

function buildPages(){
  const pagesEl = document.getElementById("pages");
  const isPdf = !!DATA.pdf_b64;
  (DATA.page_info || []).forEach(p => {
    const pg = el("div","pg");
    pg.style.aspectRatio = p.width + " / " + p.height;
    if (isPdf){
      const c = el("canvas");
      pg.append(c);
      canvases[p.page] = c;
    } else {
      const img = el("img");
      img.src = DATA.file_url;
      pg.append(img);
    }
    const ov = el("div","ov");
    ov.style.position = "absolute"; ov.style.inset = "0";
    pg.append(ov);
    overlays[p.page] = ov;
    pagesEl.append(pg);
  });
}

function attachBoxes(f, regions){
  f.boxes = [];
  (regions || []).forEach(r => {
    const ov = overlays[r.page];
    const info = (DATA.page_info || []).find(p => p.page === r.page);
    if (!ov || !info || !r.polygon || r.polygon.length < 8) return;
    const b = bbox(r.polygon);
    const pad = Math.min(info.width, info.height) * 0.004;
    const box = el("div","box");
    box.style.left = ((b.x0 - pad) / info.width * 100) + "%";
    box.style.top = ((b.y0 - pad) / info.height * 100) + "%";
    box.style.width = ((b.x1 - b.x0 + pad * 2) / info.width * 100) + "%";
    box.style.height = ((b.y1 - b.y0 + pad * 2) / info.height * 100) + "%";
    box.addEventListener("click", () => { f.input.focus(); });
    ov.append(box);
    f.boxes.push(box);
  });
}

function activate(f){
  if (activeField) activeField.boxes.forEach(b => b.classList.remove("active"));
  activeField = f;
  f.boxes.forEach(b => b.classList.add("active"));
  const b = f.boxes[0];
  if (!b) return;
  const pagesEl = document.getElementById("pages");
  const pr = pagesEl.getBoundingClientRect(), br = b.getBoundingClientRect();
  const top = br.top - pr.top + pagesEl.scrollTop;
  const left = br.left - pr.left + pagesEl.scrollLeft;
  pagesEl.scrollTo({top: Math.max(0, top - pagesEl.clientHeight / 2),
                    left: Math.max(0, left - pagesEl.clientWidth / 2), behavior: "smooth"});
}

function b64ToBytes(b64){
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

async function renderPdf(){
  // A cross-origin worker is blocked from file://, so load it through a blob URL.
  const code = await (await fetch(PDFJS_BASE + "pdf.worker.min.js")).text();
  pdfjsLib.GlobalWorkerOptions.workerSrc =
    URL.createObjectURL(new Blob([code], {type: "text/javascript"}));
  pdfDoc = await pdfjsLib.getDocument({
    data: b64ToBytes(DATA.pdf_b64),
    // Draw glyphs as vector paths: FontFace loading is unreliable from file:// + blob worker.
    disableFontFace: true,
    // CMaps are needed by CJK fonts that use predefined encodings.
    cMapUrl: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/cmaps/",
    cMapPacked: true,
    standardFontDataUrl: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/standard_fonts/",
  }).promise;
  await rerender();
}

// Render every page at the resolution its current on-screen size needs (so zooming stays sharp).
async function rerender(){
  if (!pdfDoc) return;
  const token = ++renderToken;
  const dpr = window.devicePixelRatio || 1;
  for (let i = 1; i <= pdfDoc.numPages; i++){
    const c = canvases[i];
    if (!c) continue;
    const page = await pdfDoc.getPage(i);
    if (token !== renderToken) return;
    const base = page.getViewport({scale: 1});
    const cssW = c.parentElement.clientWidth || 600;
    const scale = Math.min(4096 / base.width, Math.max(1, cssW * dpr / base.width));
    const vp = page.getViewport({scale});
    // Draw off-screen first, then swap in, so the page never flashes blank.
    const off = document.createElement("canvas");
    off.width = vp.width; off.height = vp.height;
    await page.render({canvasContext: off.getContext("2d"), viewport: vp}).promise;
    if (token !== renderToken) return;
    c.width = vp.width; c.height = vp.height;
    c.getContext("2d").drawImage(off, 0, 0);
  }
}

function setZoom(z){
  const pagesEl = document.getElementById("pages");
  z = Math.min(4, Math.max(0.5, z));
  // Keep the point at the centre of the view fixed while zooming.
  const cx = (pagesEl.scrollLeft + pagesEl.clientWidth / 2) / pagesEl.scrollWidth;
  const cy = (pagesEl.scrollTop + pagesEl.clientHeight / 2) / pagesEl.scrollHeight;
  zoom = z;
  pagesEl.style.setProperty("--zoom", z);
  document.getElementById("zval").textContent = Math.round(z * 100) + "%";
  pagesEl.scrollLeft = cx * pagesEl.scrollWidth - pagesEl.clientWidth / 2;
  pagesEl.scrollTop = cy * pagesEl.scrollHeight - pagesEl.clientHeight / 2;
  clearTimeout(zoomTimer);
  zoomTimer = setTimeout(rerender, 200);
}

function pdfFallback(err){
  console.error(err);
  const pagesEl = document.getElementById("pages");
  pagesEl.replaceChildren();
  const note = el("p","note","PDF.js を読み込めなかったため、通常のプレビューで表示しています (ハイライトは使えません)。");
  const frame = el("iframe");
  frame.src = URL.createObjectURL(new Blob([b64ToBytes(DATA.pdf_b64)], {type: "application/pdf"}));
  pagesEl.append(note, frame);
  document.getElementById("showall").disabled = true;
}

// ---------- form ----------
function makeField(cell, compact){
  const input = el("input","val");
  input.type = "text";
  input.value = cell && cell.value != null ? String(cell.value) : "";
  const badge = el("span","badge");
  const f = {input, badge, boxes: [], conf: cell && cell.confidence != null ? cell.confidence : null,
             orig: input.value, level: "missing"};
  f.update = () => {
    const edited = input.value !== f.orig;
    f.level = edited ? "edited"
      : f.conf == null ? "missing"
      : f.conf >= hi ? "ok" : f.conf >= lo ? "warn" : "bad";
    input.dataset.level = f.level;
    badge.dataset.level = f.level;
    f.boxes.forEach(b => b.dataset.level = f.level);
    const num = f.conf == null ? "" : f.conf.toFixed(2) + " ";
    badge.textContent = compact ? num + ICON[f.level] : num + ICON[f.level] + " " + TEXT[f.level];
    badge.title = TEXT[f.level];
  };
  input.addEventListener("input", refreshAll);
  input.addEventListener("focus", () => activate(f));
  attachBoxes(f, cell && cell.regions);
  fields.push(f);
  return f;
}

function addRow(container, label, cell){
  const row = el("div","row");
  row.dataset.row = "1";
  const f = makeField(cell, false);
  row.append(el("label", null, label), f.input, f.badge);
  container.append(row);
  rows.push({el: row, fields: [f]});
}

function addTable(container, title, data, cols, emptyNote){
  const sec = el("section");
  sec.append(el("h3", null, title));
  if (!data || !data.length){
    sec.append(el("p","note", emptyNote));
    container.append(sec);
    return;
  }
  const table = el("table");
  const head = el("tr");
  head.append(el("th", null, "#"));
  cols.forEach(c => head.append(el("th", null, c[1])));
  table.append(head);
  data.forEach((item, i) => {
    const tr = el("tr");
    tr.dataset.row = "1";
    tr.append(el("td", null, String(i + 1)));
    const fs = [];
    cols.forEach(c => {
      const td = el("td");
      const f = makeField(item[c[0]], true);
      td.append(f.input, f.badge);
      tr.append(td);
      fs.push(f);
    });
    table.append(tr);
    rows.push({el: tr, fields: fs});
  });
  sec.append(table);
  container.append(sec);
}

function refreshAll(){
  fields.forEach(f => f.update());
  rows.forEach(r => {
    const levels = r.fields.map(f => f.level);
    r.el.dataset.level = PRIORITY.find(p => levels.includes(p));
  });
  const counts = {};
  fields.forEach(f => counts[f.level] = (counts[f.level] || 0) + 1);
  const chips = document.getElementById("chips");
  chips.replaceChildren();
  PRIORITY.forEach(l => {
    if (!counts[l]) return;
    const c = el("span","chip", ICON[l] + " " + TEXT[l] + " " + counts[l]);
    c.dataset.level = l;
    chips.append(c);
  });
}

function init(){
  document.getElementById("fname").textContent = DATA.file + " (" + DATA.pages + " ページ)";
  const hasPages = (DATA.page_info || []).length > 0;
  if (hasPages) buildPages();
  else document.getElementById("showall").disabled = true;

  const content = document.getElementById("content");
  const inv = (DATA.invoices || [])[0];
  if (!inv){
    content.append(el("p","note","請求書として認識できませんでした。"));
  } else {
    const head = el("section");
    head.append(el("h3", null, "基本情報 (文書全体の信頼度 " +
      (inv.doc_confidence != null ? inv.doc_confidence.toFixed(2) : "-") + ")"));
    const keys = EXPECTED.concat(Object.keys(inv.header).filter(k => !EXPECTED.includes(k)));
    keys.forEach(k => addRow(head, LABELS[k] || k, inv.header[k]));
    content.append(head);

    addTable(content, "明細", inv.items, ITEM_COLS, "明細が抽出されませんでした。");
    addTable(content, "税率別内訳 (TaxDetails)", inv.tax_details, TAX_COLS,
      "モデルから返されませんでした。OCR テキストからの補完が必要です。");
    content.append(el("p","note",
      "項目をクリックすると、左の書類上の該当箇所が強調されます。枠をクリックしても該当項目に移動します。" +
      "色は信頼度の閾値で決まります。値を書き換えると「修正済」(青) になります。" +
      "信頼度は正解の確率ではなく、モデルの自信度です。"));
    refreshAll();
  }

  if (!hasPages){
    // No position data: plain preview, no highlights.
    const pagesEl = document.getElementById("pages");
    const frame = el("iframe");
    frame.src = DATA.file_url;
    pagesEl.append(frame);
  } else if (DATA.pdf_b64){
    renderPdf().catch(pdfFallback);
  }
}

document.getElementById("hi").addEventListener("input", e => { hi = parseFloat(e.target.value) || 0; refreshAll(); });
document.getElementById("lo").addEventListener("input", e => { lo = parseFloat(e.target.value) || 0; refreshAll(); });
document.getElementById("only").addEventListener("change", e => document.body.classList.toggle("only-issues", e.target.checked));
document.getElementById("showall").addEventListener("change", e => document.getElementById("app").classList.toggle("show-all", e.target.checked));
document.getElementById("zin").addEventListener("click", () => setZoom(zoom * 1.25));
document.getElementById("zout").addEventListener("click", () => setZoom(zoom / 1.25));
document.getElementById("zfit").addEventListener("click", () => setZoom(1));
// Ctrl/Cmd + wheel (and trackpad pinch, which arrives as ctrl+wheel) zooms the document.
document.getElementById("pages").addEventListener("wheel", e => {
  if (!(e.ctrlKey || e.metaKey)) return;
  e.preventDefault();
  setZoom(zoom * Math.exp(Math.max(-0.25, Math.min(0.25, -e.deltaY * 0.01))));
}, {passive: false});
// Re-render sharply if the window is resized.
window.addEventListener("resize", () => { clearTimeout(zoomTimer); zoomTimer = setTimeout(rerender, 200); });
init();
</script>
</body>
</html>
'''


def regions(field):
    """Bounding regions of a raw DocumentField as [{page, polygon}]."""
    return [
        {"page": r["pageNumber"], "polygon": r["polygon"]}
        for r in (field or {}).get("boundingRegions", []) or []
    ]


def merge_positions(data: dict, raw: dict) -> None:
    """Copy page sizes and per-field positions from the raw response into data."""
    data["page_info"] = [
        {"page": p["pageNumber"], "width": p["width"], "height": p["height"]}
        for p in raw.get("pages", [])
    ]
    for inv, rdoc in zip(data["invoices"], raw.get("documents", [])):
        rfields = rdoc.get("fields", {})
        for name, cell in inv["header"].items():
            cell["regions"] = regions(rfields.get(name))
        for key, rname in (("items", "Items"), ("tax_details", "TaxDetails")):
            rarr = (rfields.get(rname) or {}).get("valueArray", []) or []
            for row, ritem in zip(inv[key], rarr):
                obj = ritem.get("valueObject", {})
                for col, cell in row.items():
                    cell["regions"] = regions(obj.get(col))


def build(json_path: Path) -> Path:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    src_file = json_path.parent / data["file"]
    data["file_url"] = quote(data["file"])

    raw_path = json_path.with_suffix(".raw.json")
    if raw_path.exists():
        merge_positions(data, json.loads(raw_path.read_text(encoding="utf-8")))
    else:
        print(f"note: {raw_path.name} not found, highlights disabled")

    if src_file.suffix.lower() == ".pdf" and src_file.exists():
        data["pdf_b64"] = base64.b64encode(src_file.read_bytes()).decode("ascii")

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = json_path.with_suffix(".review.html")
    out.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        print("wrote", build(Path(arg)))
