using System.Globalization;
using System.Text.Json.Nodes;
using Azure;
using Azure.AI.DocumentIntelligence;

namespace InvoiceApi;

/// <summary>Runs prebuilt-invoice and shapes the result for the web UI (value, confidence, position per field).</summary>
public static class InvoiceAnalyzer
{
    static readonly string[] HeaderFields =
    {
        "VendorName", "VendorAddress", "CustomerName", "InvoiceId",
        "InvoiceDate", "DueDate", "SubTotal", "TotalTax", "InvoiceTotal",
        "AmountDue", "PurchaseOrder", "VendorTaxId", "CustomerTaxId", "PaymentTerm",
    };
    static readonly string[] ItemCols = { "Description", "Quantity", "Unit", "UnitPrice", "Amount", "Tax", "ProductCode" };
    static readonly string[] TaxCols = { "Description", "Rate", "NetAmount", "Amount" };
    static readonly string[] PaymentCols = { "IBAN", "SWIFT", "BPayBillerCode", "BPayReference" };

    public static async Task<JsonObject> AnalyzeAsync(
        DocumentIntelligenceClient client, BinaryData content, string fileName, CancellationToken ct = default)
    {
        var options = new AnalyzeDocumentOptions("prebuilt-invoice", content);
        Operation<AnalyzeResult> op = await client.AnalyzeDocumentAsync(WaitUntil.Completed, options, cancellationToken: ct);
        AnalyzeResult result = op.Value;

        var invoices = new JsonArray();
        foreach (var doc in result.Documents)
        {
            var fields = doc.Fields;
            var header = new JsonObject();
            foreach (var name in HeaderFields)
            {
                if (fields.TryGetValue(name, out var f) && Cell(f) is { } cell)
                {
                    header[name] = cell;
                }
            }

            invoices.Add(new JsonObject
            {
                ["doc_confidence"] = doc.Confidence,
                ["header"] = header,
                ["items"] = Rows(fields, "Items", ItemCols),
                ["tax_details"] = Rows(fields, "TaxDetails", TaxCols),
                ["payment_details"] = Rows(fields, "PaymentDetails", PaymentCols),
                ["all_field_names"] = new JsonArray(fields.Keys.Order().Select(k => (JsonNode)JsonValue.Create(k)!).ToArray()),
            });
        }

        var pageInfo = new JsonArray();
        foreach (var pg in result.Pages)
        {
            pageInfo.Add(new JsonObject
            {
                ["page"] = pg.PageNumber,
                ["width"] = pg.Width,
                ["height"] = pg.Height,
            });
        }

        return new JsonObject
        {
            ["file"] = fileName,
            ["pages"] = result.Pages.Count,
            ["invoices"] = invoices,
            ["page_info"] = pageInfo,
        };
    }

    static JsonObject? Cell(DocumentField? f)
    {
        var value = Format(f);
        if (f is null || value is null)
        {
            return null;
        }
        return new JsonObject
        {
            ["value"] = value,
            ["confidence"] = f.Confidence,
            ["regions"] = Regions(f),
        };
    }

    static string? Format(DocumentField? f)
    {
        if (f is null)
        {
            return null;
        }
        var inv = CultureInfo.InvariantCulture;
        if (f.FieldType == DocumentFieldType.Currency && f.ValueCurrency is { } cur)
        {
            return $"{cur.Amount.ToString("N0", inv)} {cur.CurrencyCode}".Trim();
        }
        if (f.FieldType == DocumentFieldType.Address)
        {
            return f.Content;
        }
        if (f.FieldType == DocumentFieldType.Date && f.ValueDate is { } d)
        {
            return d.ToString("yyyy-MM-dd", inv);
        }
        if (f.FieldType == DocumentFieldType.String && f.ValueString is { } s)
        {
            return s;
        }
        if (f.FieldType == DocumentFieldType.Double && f.ValueDouble is { } n)
        {
            return n.ToString(inv);
        }
        if (f.FieldType == DocumentFieldType.Int64 && f.ValueInt64 is { } i)
        {
            return i.ToString(inv);
        }
        return f.Content;
    }

    static JsonArray Regions(DocumentField f)
    {
        var arr = new JsonArray();
        foreach (var r in f.BoundingRegions)
        {
            arr.Add(new JsonObject
            {
                ["page"] = r.PageNumber,
                ["polygon"] = new JsonArray(r.Polygon.Select(v => (JsonNode)JsonValue.Create(v)!).ToArray()),
            });
        }
        return arr;
    }

    static JsonArray Rows(IReadOnlyDictionary<string, DocumentField> fields, string name, string[] cols)
    {
        var rows = new JsonArray();
        if (!fields.TryGetValue(name, out var arr) || arr.ValueList is null)
        {
            return rows;
        }
        foreach (var item in arr.ValueList)
        {
            var row = new JsonObject();
            var obj = item.ValueDictionary;
            foreach (var col in cols)
            {
                if (obj is not null && obj.TryGetValue(col, out var f) && Cell(f) is { } cell)
                {
                    row[col] = cell;
                }
            }
            rows.Add(row);
        }
        return rows;
    }
}
