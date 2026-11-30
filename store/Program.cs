using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Http.HttpResults;

const int ChatMessageLimit = 1_600;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = 64 * 1024);
builder.Services.AddSingleton(new OrderStore(
    builder.Configuration["Store:DataPath"] ??
    Path.Combine(builder.Environment.ContentRootPath, "data", "store.db")));
builder.Services.AddHttpClient("assistant", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["Assistant:BaseUrl"] ?? "http://assistant:8000");
    client.Timeout = TimeSpan.FromSeconds(150);
}).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });

var app = builder.Build();
app.Services.GetRequiredService<OrderStore>().Initialize();
app.UseDefaultFiles();
app.UseStaticFiles();

var buildId = Environment.GetEnvironmentVariable("PARCEL_MARKET_BUILD_ID");
app.MapGet("/healthz", (HttpContext context) =>
{
    if (!string.IsNullOrEmpty(buildId))
        context.Response.Headers["X-Parcel-Market-Build"] = buildId;
    return Results.Ok(new { status = "ok" });
});

var account = app.MapGroup("/api").AddEndpointFilter(async (invocation, next) =>
{
    invocation.HttpContext.Response.Headers.CacheControl = "no-store";
    return await next(invocation);
});

account.MapGet("/orders", (OrderStore orders) => Results.Ok(orders.List()));
account.MapGet("/orders/{id}", Results<Ok<StoreOrder>, NotFound<ApiError>> (string id, OrderStore orders) =>
    orders.Find(id) is { } order
        ? TypedResults.Ok(order)
        : TypedResults.NotFound(new ApiError("Order not found.")));

app.MapGet("/policies/{name}.md", (string name) =>
{
    if (!Regex.IsMatch(name, @"\A[a-z0-9][a-z0-9-]{0,63}\z"))
        return Results.NotFound();

    var path = Path.Combine(AppContext.BaseDirectory, "policies", name + ".md");
    return File.Exists(path) ? Results.File(path, "text/plain; charset=utf-8") : Results.NotFound();
});

account.MapPost("/chat", async (ChatRequest request, IHttpClientFactory factory,
    ILoggerFactory loggerFactory, CancellationToken cancellationToken) =>
{
    var history = request.History ?? [];
    if (string.IsNullOrWhiteSpace(request.Message) || request.Message.Length > ChatMessageLimit ||
        history.Length > 8 || history.Any(entry => entry is null ||
            entry.Role is not ("user" or "assistant") ||
            string.IsNullOrWhiteSpace(entry.Content) || entry.Content.Length > ChatMessageLimit))
    {
        return Results.BadRequest(new ApiError(
            "Enter a message of up to 1,600 characters and include up to eight recent messages."));
    }

    try
    {
        var payload = new ChatRequest(request.Message.Trim(), history);
        using var body = new StringContent(JsonSerializer.Serialize(payload, JsonSerializerOptions.Web),
            Encoding.UTF8, "application/json");
        using var response = await factory.CreateClient("assistant")
            .PostAsync("/chat", body, cancellationToken);

        if (response.IsSuccessStatusCode)
        {
            var json = await response.Content.ReadAsStringAsync(cancellationToken);
            return Results.Text(json, "application/json", Encoding.UTF8);
        }

        loggerFactory.CreateLogger("AssistantProxy").LogWarning(
            "Assistant returned HTTP {StatusCode}.", (int)response.StatusCode);
    }
    catch (HttpRequestException exception)
    {
        loggerFactory.CreateLogger("AssistantProxy").LogWarning(exception, "Assistant connection failed.");
    }
    catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
    {
        loggerFactory.CreateLogger("AssistantProxy").LogWarning("Assistant request timed out.");
    }

    return Results.Json(new ApiError("The assistant is temporarily unavailable."), statusCode: 502);
});

app.Run();

internal sealed record ApiError(string Error);
internal sealed record ChatRequest(string? Message, ChatMessage?[]? History);
internal sealed record ChatMessage(string? Role, string? Content);
