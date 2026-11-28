# Invoice OCR POC (Azure AI Document Intelligence)

`prebuilt-invoice` モデルで請求書 (PDF/JPG/PNG) からヘッダー項目と明細行を抽出します。

## 1. Azure リソース作成
1. Azure Portal で「Document Intelligence」リソースを作成 (F0 無料枠: 月500ページ、先頭2ページまで)
2. 「キーとエンドポイント」からエンドポイントと KEY1 を控える

## 2. セットアップ
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

プロジェクト直下に `.env` を作成 (gitignore 済み):
```
DOCINTEL_ENDPOINT=https://<your-resource>.cognitiveservices.azure.com/
DOCINTEL_KEY=<your-key>
```

## 3. 実行
```bash
python analyze_invoice.py samples/invoice.pdf
```
標準出力にサマリー、`samples/invoice.json` に項目ごとの値と信頼度 (confidence) を出力します。

## C# 版 (InvoiceOcr/)
.NET 8 SDK が必要です。Python 版と同じ JSON / 確認画面 (.review.html) を出力します。
```bash
export DOCINTEL_ENDPOINT=...   # 1Password なら op read で設定
export DOCINTEL_KEY=...
dotnet run --project InvoiceOcr -- analyze samples/sample_invoice.pdf
dotnet run --project InvoiceOcr -- review samples/sample_invoice.json   # HTML だけ再生成 (Azure 呼び出しなし)
```
HTML テンプレートは `InvoiceOcr/review.template.html` (Python 版の `build_review.py` と同内容のコピー)。

## 抽出される主な項目
VendorName / CustomerName / InvoiceId / InvoiceDate / DueDate / SubTotal / TotalTax / InvoiceTotal / AmountDue、明細 (Description / Quantity / UnitPrice / Amount)

## POC で見るべき点
- 日本語請求書の精度 (登録番号 T+13桁、税率別小計、軒数の多い明細)
- confidence の分布 → 人手確認の閾値設計
- 取れない項目は Custom extraction model で補う検討
