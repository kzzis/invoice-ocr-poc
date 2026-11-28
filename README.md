# 請求書 OCR 検証 (Azure AI Document Intelligence)

請求書の画像 / PDF を `prebuilt-invoice` モデルで読み取り、抽出結果を **信頼度で色分け** して確認する POC です。
ファイルのアップロードと、カメラ撮影の両方で試せます。

- バックエンド: ASP.NET Core 8 (C#)
- フロントエンド: React + TypeScript (Vite)

## 構成
| パス | 内容 |
|---|---|
| `InvoiceApi/` | `POST /api/analyze` で画像・PDF を受け取り、Azure を呼んで値・信頼度・位置を JSON で返す API。ファイルは保存・ログ出力しない |
| `invoice-web/` | 画面。ファイル選択 / ドラッグ&ドロップ / ライブカメラ撮影、色分けフォーム、書類上のハイライト、ズーム |
| `samples/` | テスト用の架空の請求書 PDF (会社名・金額・登録番号はすべて架空) |

## 前提
- .NET 8 SDK、Node.js 18 以上
- Azure の Document Intelligence リソース

### Azure リソースの作成
1. Azure Portal で「Document Intelligence」リソースを作成 (F0 無料枠: 月500ページ、PDF は先頭2ページまで)
2. 「キーとエンドポイント」から **エンドポイント** と **KEY 1** を控える

キーはコードやファイルに書かず、環境変数で渡します (1Password の場合は下記)。

## 起動 (ターミナルを2つ)
```bash
# 1) API  → http://localhost:5080
export DOCINTEL_ENDPOINT=$(op read "op://<保管庫>/<アイテム>/<エンドポイントのフィールド>")
export DOCINTEL_KEY=$(op read "op://<保管庫>/<アイテム>/<キーのフィールド>")
dotnet run --project InvoiceApi

# 2) 画面  → http://localhost:5173  (/api は Vite が API に転送するので CORS 設定は不要)
cd invoice-web
npm install
npm run dev
```
`op` を使わない場合は、`export DOCINTEL_ENDPOINT=...` `export DOCINTEL_KEY=...` で直接設定してください。

### スマホで試す
ライブカメラは HTTPS 必須です。自己署名証明書で起動します (ブラウザの警告は続行)。
```bash
cd invoice-web
HTTPS=1 npm run dev -- --host     # → https://<MacのIP>:5173 をスマホで開く
```
「カメラアプリで撮影 (スマホ)」ボタンは HTTPS でなくても動きます (OS のカメラアプリが開く)。

## 画面の使い方
- 右のフォームの項目をクリック → 左の書類上で該当箇所が強調される (枠をクリックしても移動)
- 色: 緑 = OK / 黄 = 要確認 / 赤 = 要修正 / 灰 = 未検出 / 青 = 修正済 (閾値は画面上で変更可、既定 0.90 / 0.70)
- ズーム: 「+」「−」「幅」ボタン、または Ctrl/Cmd + ホイール (トラックパッドのピンチ)
- 撮影・読み込んだ画像は、送信前に EXIF の向きを反映して最大 3000px の JPEG に揃える (枠のずれ防止)

## API
```
POST /api/analyze   multipart/form-data, フィールド名 "file"
                    対応: PDF / JPEG / PNG / BMP / TIFF / HEIF、10MB まで
GET  /api/health
```
応答は、基本情報 (`header`)・明細 (`items`)・税率別内訳 (`tax_details`) の各項目について
`{ value, confidence, regions[{ page, polygon }] }` を返します。`page_info` は各ページの寸法です。

## 既知の制限 (POC で確認済み)
- `prebuilt-invoice` は、日本のインボイス制度の **登録番号 (T+13桁)** と **税率別の内訳** を項目として返さない
  (OCR の全文には含まれる)。画面では「未検出」と表示される。補うなら、OCR テキストからの正規表現、
  クエリフィールド (add-on)、カスタム抽出モデルのいずれか。
- 宛先は「御中」付きで返る。後処理で外す必要がある。
- 半角カナは全角に正規化されて返る。
- 信頼度は「正解の確率」ではなく、モデルの自信度。

## 取り扱い上の注意
- 解析のために、画像は Azure に送信されます。実在の請求書は、個人情報・取引情報の扱いを確認してから使ってください。
- 実在の請求書は `samples/private/` に置いてください (git の管理対象外)。
