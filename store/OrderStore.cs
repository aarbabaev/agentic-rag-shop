using Microsoft.Data.Sqlite;

internal sealed class OrderStore(string dataPath)
{
    // In a real storefront this comes from the authenticated server-side account.
    private const string DemoShopperId = "demo-shopper";

    private const string ReadOrders = """
        SELECT o.id, o.product, o.category, o.image, o.placed_on, o.status,
               o.delivered_on, o.estimated_delivery_on, o.total_minor, o.currency,
               p.status AS payment_status, p.attempted_on, p.failure_reason
        FROM orders AS o
        JOIN payment_transactions AS p
          ON p.order_id = o.id AND p.shopper_id = o.shopper_id
         AND p.attempt = (
             SELECT MAX(latest.attempt)
             FROM payment_transactions AS latest
             WHERE latest.order_id = o.id AND latest.shopper_id = o.shopper_id
         )
        WHERE o.shopper_id = $shopper AND ($id IS NULL OR o.id = $id)
        ORDER BY o.placed_on DESC, o.id DESC
        """;

    public void Initialize()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(dataPath))!);
        using var connection = Open(SqliteOpenMode.ReadWriteCreate);
        using var transaction = connection.BeginTransaction();

        using var versionCommand = connection.CreateCommand();
        versionCommand.Transaction = transaction;
        versionCommand.CommandText = "PRAGMA user_version";
        var version = Convert.ToInt64(versionCommand.ExecuteScalar());

        if (version == 0)
        {
            RunScript(connection, transaction, "schema.sql");
            var dubaiToday = DateTimeOffset.UtcNow.ToOffset(TimeSpan.FromHours(4));
            RunScript(connection, transaction, "seed.sql", dubaiToday.ToString("yyyy-MM-dd",
                System.Globalization.CultureInfo.InvariantCulture));
            versionCommand.CommandText = "PRAGMA user_version = 1";
            versionCommand.ExecuteNonQuery();
        }
        else if (version != 1)
        {
            throw new InvalidOperationException($"Database schema version {version} is unsupported.");
        }

        transaction.Commit();
    }

    public IReadOnlyList<StoreOrder> List() => Read(null);

    public StoreOrder? Find(string id) => Read(id).SingleOrDefault();

    private IReadOnlyList<StoreOrder> Read(string? id)
    {
        using var connection = Open(SqliteOpenMode.ReadOnly);
        using var command = connection.CreateCommand();
        command.CommandText = ReadOrders;
        command.Parameters.AddWithValue("$shopper", DemoShopperId);
        command.Parameters.AddWithValue("$id", (object?)id ?? DBNull.Value);

        var results = new List<StoreOrder>();
        using var reader = command.ExecuteReader();
        while (reader.Read())
        {
            results.Add(new StoreOrder(
                reader.GetString(0), reader.GetString(1), reader.GetString(2),
                reader.GetString(3), reader.GetString(4), reader.GetString(5),
                GetNullableString(reader, 6), GetNullableString(reader, 7),
                reader.GetInt64(8), reader.GetString(9), new OrderPayment(
                    reader.GetString(10), reader.GetString(11), GetNullableString(reader, 12))));
        }

        return results;
    }

    private SqliteConnection Open(SqliteOpenMode mode)
    {
        var settings = new SqliteConnectionStringBuilder
        {
            DataSource = dataPath,
            Mode = mode,
            ForeignKeys = true
        };

        var connection = new SqliteConnection(settings.ConnectionString);
        connection.Open();
        return connection;
    }

    private static void RunScript(SqliteConnection connection, SqliteTransaction transaction, string fileName,
        string? today = null)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "db", fileName));
        if (today is not null)
            command.Parameters.AddWithValue("$today", today);
        command.ExecuteNonQuery();
    }

    private static string? GetNullableString(SqliteDataReader reader, int column) =>
        reader.IsDBNull(column) ? null : reader.GetString(column);
}

internal sealed record StoreOrder(string Id, string Product, string Category, string Image, string PlacedOn,
    string Status, string? DeliveredOn, string? EstimatedDeliveryOn, long TotalMinor, string Currency,
    OrderPayment Payment);

internal sealed record OrderPayment(string Status, string AttemptedOn, string? FailureReason);
