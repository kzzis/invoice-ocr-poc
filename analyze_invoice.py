"""Azure AI Document Intelligence (prebuilt-invoice) POC.

Usage:
    python analyze_invoice.py samples/invoice.pdf [more files...]

Writes <file>.json next to each input and prints a summary.
"""
import json
import os
import sys
from pathlib import Path

from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv

load_dotenv()

HEADER_FIELDS = [
    "VendorName", "VendorAddress", "CustomerName", "InvoiceId",
    "InvoiceDate", "DueDate", "SubTotal", "TotalTax", "InvoiceTotal",
    "AmountDue", "PurchaseOrder", "VendorTaxId", "CustomerTaxId", "PaymentTerm",
]


def field_value(f):
    """Return (display value, confidence) for a DocumentField."""
    if f is None:
        return None, None
    conf = f.get("confidence")
    cur = f.get("valueCurrency")
    if cur:
        return f"{cur.get('amount'):,.0f} {cur.get('currencyCode', '')}".strip(), conf
    # Addresses: the raw text is easier to read than the structured dict.
    if f.get("valueAddress"):
        return f.get("content"), conf
    typed = f.get("valueDate") or f.get("valueString") or f.get("valueNumber")
    return (typed if typed is not None else f.get("content")), conf


def parse_object_array(f, keys):
    """Parse an array-of-objects field (Items, TaxDetails, PaymentDetails)."""
    rows = []
    for item in (f or {}).get("valueArray", []) or []:
        obj = item.get("valueObject", {})
        row = {}
        for key in keys:
            value, conf = field_value(obj.get(key))
            if value is not None:
                row[key] = {"value": value, "confidence": conf}
        rows.append(row)
    return rows


def analyze(client, path: Path) -> dict:
    with open(path, "rb") as fh:
        poller = client.begin_analyze_document(
            "prebuilt-invoice", body=fh, content_type="application/octet-stream"
        )
    result = poller.result()

    invoices = []
    for doc in result.documents or []:
        fields = doc.fields or {}
        header = {}
        for name in HEADER_FIELDS:
            value, conf = field_value(fields.get(name))
            if value is not None:
                header[name] = {"value": value, "confidence": conf}

        items = parse_object_array(
            fields.get("Items"),
            ("Description", "Quantity", "Unit", "UnitPrice", "Amount", "Tax", "ProductCode"),
        )
        tax_details = parse_object_array(
            fields.get("TaxDetails"), ("Description", "Rate", "NetAmount", "Amount")
        )
        payment_details = parse_object_array(
            fields.get("PaymentDetails"), ("IBAN", "SWIFT", "BPayBillerCode", "BPayReference")
        )

        invoices.append({
            "doc_confidence": doc.confidence, "header": header, "items": items,
            "tax_details": tax_details, "payment_details": payment_details,
            # Every field name the model returned, so we can see what exists.
            "all_field_names": sorted(fields.keys()),
        })

    summary = {"file": path.name, "pages": len(result.pages or []), "invoices": invoices}
    return summary, result.as_dict()


def print_summary(out: dict) -> None:
    print(f"\n=== {out['file']} ({out['pages']} pages) ===")
    for i, inv in enumerate(out["invoices"], 1):
        print(f"-- invoice #{i} (confidence {inv['doc_confidence']:.2f})")
        for k, v in inv["header"].items():
            print(f"  {k:14} {v['value']}  [{v['confidence']:.2f}]")
        for j, row in enumerate(inv["items"], 1):
            cells = "  ".join(f"{k}={v['value']}[{v['confidence']:.2f}]" for k, v in row.items())
            print(f"  item {j}: {cells}")
        for j, row in enumerate(inv["tax_details"], 1):
            cells = "  ".join(f"{k}={v['value']}[{v['confidence']:.2f}]" for k, v in row.items())
            print(f"  tax {j}: {cells}")
        for j, row in enumerate(inv["payment_details"], 1):
            cells = "  ".join(f"{k}={v['value']}[{v['confidence']:.2f}]" for k, v in row.items())
            print(f"  payment {j}: {cells}")
        print(f"  returned fields: {', '.join(inv['all_field_names'])}")


def main(paths: list[str]) -> None:
    endpoint, key = os.environ.get("DOCINTEL_ENDPOINT"), os.environ.get("DOCINTEL_KEY")
    if not endpoint or not key:
        sys.exit("Set DOCINTEL_ENDPOINT and DOCINTEL_KEY (see .env.example)")
    client = DocumentIntelligenceClient(endpoint, AzureKeyCredential(key))

    for p in map(Path, paths):
        out, raw = analyze(client, p)
        p.with_suffix(".json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
        p.with_suffix(".raw.json").write_text(
            json.dumps(raw, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
        print_summary(out)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
