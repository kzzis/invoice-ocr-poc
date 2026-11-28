// Azure AI Document Intelligence (prebuilt-invoice) POC in C#.
//
//   dotnet run --project InvoiceOcr -- analyze samples/invoice.pdf [more files...]
//       Calls Azure, writes <file>.json, <file>.raw.json and <file>.review.html.
//   dotnet run --project InvoiceOcr -- review samples/invoice.json [more.json ...]
//       Rebuilds <file>.review.html from an existing JSON (no Azure call).
//
// Env: DOCINTEL_ENDPOINT, DOCINTEL_KEY

using System.ClientModel.Primitives;
using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using Azure;
using Azure.AI.DocumentIntelligence;

const string Usage = """
    Usage:
      InvoiceOcr analyze <file> [more files...]
      InvoiceOcr review  <file.json> [more.json ...]
    """;

if (args.Length < 2 || args[0] is not ("analyze" or "review"))
{
    Console.Error.WriteLine(Usage);
    return 1;
}

var paths = args.Skip(1).ToArray();

if (args[0] == "review")
{
    foreach (var p in paths)
    {
        Console.WriteLine($"wrote {Review.Build(p)}");
    }
    return 0;
}

var endpoint = Environment.GetEnvironmentVariable("DOCINTEL_ENDPOINT");
var key = Environment.GetEnvironmentVariable("DOCINTEL_KEY");
if (string.IsNullOrEmpty(endpoint) || string.IsNullOrEmpty(key))
{
    Console.Error.WriteLine("Set DOCINTEL_ENDPOINT and DOCINTEL_KEY");
    return 1;
}

var client = new DocumentIntelligenceClient(new Uri(endpoint), new AzureKeyCredential(key));
foreach (var p in paths)
{
    var (summary, raw) = await Analyzer.AnalyzeAsync(client, p);

    var jsonPath = Path.ChangeExtension(p, ".json");
    File.WriteAllText(jsonPath, summary.ToJsonString(Json.Options));
    File.WriteAllText(Path.ChangeExtension(p, ".raw.json"), raw);
    Analyzer.PrintSummary(summary);
    Console.WriteLine($"\nwrote {Review.Build(jsonPath)}");
}
return 0;

static class Json
{
    // Keep Japanese readable (no \uXXXX escapes).
    public static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = true,
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };
}

static class Analyzer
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

    public static async Task<(JsonObject Summary, string Raw)> AnalyzeAsync(DocumentIntelligenceClient client, string path)
    {
        var bytes = await File.ReadAllBytesAsync(path);
        var options = new AnalyzeDocumentOptions("prebuilt-invoice", BinaryData.FromBytes(bytes));
        Operation<AnalyzeResult> op = await client.AnalyzeDocumentAsync(WaitUntil.Completed, options);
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
                // Every field name the model returned, to see what exists.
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

        var summary = new JsonObject
        {
            ["file"] = Path.GetFileName(path),
            ["pages"] = result.Pages.Count,
            ["invoices"] = invoices,
            ["page_info"] = pageInfo,
        };

        // Full response in the service's wire format, for later inspection.
        var raw = JsonNode.Parse(ModelReaderWriter.Write(result).ToString())!.ToJsonString(Json.Options);
        return (summary, raw);
    }

    // Display value (null when the field has nothing) + confidence + position.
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
            return f.Content;   // raw text is easier to read than the structured address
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

    // Array-of-objects field (Items, TaxDetails, PaymentDetails).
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

    public static void PrintSummary(JsonObject summary)
    {
        Console.WriteLine($"\n=== {summary["file"]} ({summary["pages"]} pages) ===");
        var n = 0;
        foreach (var inv in summary["invoices"]!.AsArray())
        {
            Console.WriteLine($"-- invoice #{++n} (confidence {Conf(inv!["doc_confidence"])})");
            foreach (var (k, v) in inv["header"]!.AsObject())
            {
                Console.WriteLine($"  {k,-14} {v!["value"]}  [{Conf(v["confidence"])}]");
            }
            PrintRows(inv, "items", "item");
            PrintRows(inv, "tax_details", "tax");
            PrintRows(inv, "payment_details", "payment");
            var names = string.Join(", ", inv["all_field_names"]!.AsArray().Select(x => x!.GetValue<string>()));
            Console.WriteLine($"  returned fields: {names}");
        }
    }

    static void PrintRows(JsonNode inv, string prop, string label)
    {
        var i = 0;
        foreach (var row in inv[prop]!.AsArray())
        {
            var cells = string.Join("  ", row!.AsObject().Select(kv => $"{kv.Key}={kv.Value!["value"]}[{Conf(kv.Value["confidence"])}]"));
            Console.WriteLine($"  {label} {++i}: {cells}");
        }
    }

    static string Conf(JsonNode? c) =>
        // The node may hold a float (fresh from the SDK) or a parsed JSON number; read it type-agnostically.
        c is null ? "-" : double.Parse(c.ToJsonString(), CultureInfo.InvariantCulture).ToString("F2", CultureInfo.InvariantCulture);
}

static class Review
{
    // Build <file>.review.html from <file>.json (PDF preview + colored form + highlights).
    public static string Build(string jsonPath)
    {
        var data = JsonNode.Parse(File.ReadAllText(jsonPath))!.AsObject();
        var fileName = data["file"]!.GetValue<string>();
        var src = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(jsonPath))!, fileName);

        data["file_url"] = Uri.EscapeDataString(fileName);
        if (Path.GetExtension(src).Equals(".pdf", StringComparison.OrdinalIgnoreCase) && File.Exists(src))
        {
            data["pdf_b64"] = Convert.ToBase64String(File.ReadAllBytes(src));
        }

        using var stream = typeof(Review).Assembly.GetManifestResourceStream("review.template.html")
            ?? throw new InvalidOperationException("template resource not found");
        using var reader = new StreamReader(stream);
        var template = reader.ReadToEnd();

        // "</" must not appear inside the inline <script>.
        var payload = data.ToJsonString(Json.Options).Replace("</", "<\\/");
        var outPath = Path.ChangeExtension(jsonPath, ".review.html");
        File.WriteAllText(outPath, template.Replace("__DATA__", payload));
        return outPath;
    }
}
