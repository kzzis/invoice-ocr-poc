// Invoice OCR API (POC).
//   POST /api/analyze   multipart/form-data, field "file" (PDF / JPEG / PNG / BMP / TIFF / HEIF, <= 10 MB)
//   GET  /api/health
//
// Env: DOCINTEL_ENDPOINT, DOCINTEL_KEY
// The uploaded file is analyzed in memory and never written to disk or logged.

using Azure;
using Azure.AI.DocumentIntelligence;
using InvoiceApi;

var builder = WebApplication.CreateBuilder(args);

var endpoint = builder.Configuration["DOCINTEL_ENDPOINT"];
var key = builder.Configuration["DOCINTEL_KEY"];
if (string.IsNullOrEmpty(endpoint) || string.IsNullOrEmpty(key))
{
    throw new InvalidOperationException("Set DOCINTEL_ENDPOINT and DOCINTEL_KEY.");
}
builder.Services.AddSingleton(new DocumentIntelligenceClient(new Uri(endpoint), new AzureKeyCredential(key)));

// Local only by default. The React dev server proxies /api to here, so no CORS is needed.
if (Environment.GetEnvironmentVariable("ASPNETCORE_URLS") is null)
{
    builder.WebHost.UseUrls("http://localhost:5080");
}

var app = builder.Build();

const long MaxBytes = 10 * 1024 * 1024;
var allowedTypes = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
{
    "application/pdf", "image/jpeg", "image/png", "image/bmp", "image/tiff", "image/heif", "image/heic",
};

app.MapGet("/api/health", () => Results.Ok(new { ok = true }));

app.MapPost("/api/analyze", async (
    IFormFile file,
    DocumentIntelligenceClient client,
    ILogger<Program> log,
    CancellationToken ct) =>
{
    if (file.Length == 0)
    {
        return Results.BadRequest(new { error = "ファイルが空です。" });
    }
    if (file.Length > MaxBytes)
    {
        return Results.BadRequest(new { error = "ファイルが大きすぎます (10MB まで)。" });
    }
    if (!allowedTypes.Contains(file.ContentType))
    {
        return Results.BadRequest(new { error = $"未対応の形式です: {file.ContentType}" });
    }

    using var ms = new MemoryStream();
    await file.CopyToAsync(ms, ct);

    try
    {
        var summary = await InvoiceAnalyzer.AnalyzeAsync(
            client, BinaryData.FromBytes(ms.ToArray()), Path.GetFileName(file.FileName), ct);
        return Results.Ok(summary);
    }
    catch (RequestFailedException ex)
    {
        // Log status/code only: never the file name or contents.
        log.LogError("Azure analyze failed: {Status} {Code}", ex.Status, ex.ErrorCode);
        return Results.Json(new { error = "解析に失敗しました。", code = ex.ErrorCode }, statusCode: 502);
    }
}).DisableAntiforgery();

app.Run();
