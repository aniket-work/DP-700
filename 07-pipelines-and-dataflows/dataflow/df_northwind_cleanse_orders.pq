// df_northwind_cleanse_orders
// Dataflow Gen2 (Power Query Online) for Northwind Trail Outfitters, workspace test-lab.
// Source: Lakehouse lh_northwind_bronze, folder Files/raw/daily_orders (the two daily CSV batches).
// Destination: Lakehouse lh_northwind_bronze, table silver_daily_orders_clean, update method Replace.
//
// In the Fabric editor, create the source step with "Get data" > Lakehouse and pick the folder.
// The Lakehouse.Contents step below is written without workspace or item IDs on purpose:
// the editor fills those in when you select lh_northwind_bronze in test-lab.
//
// Cleansing rules (the same rules are demonstrated offline by scripts/ingestion_selector_and_validator.py):
//   1. Trim whitespace and fix casing: store_name and product_name to Title Case, channel to lower case.
//   2. Type columns. Bad numbers become errors, and rows with errors are removed.
//   3. Drop rows with a missing order_date, a quantity that is not positive, or a missing unit_price.
//   4. Remove duplicate order_id values (keep the first occurrence).
//   5. Add line_amount = quantity * unit_price.
//
// Query folding note: the source is a folder of CSV files, so these steps run in the Power Query
// engine, not at the source. Staging is useful here only if later queries reference this result.

section Section1;

shared northwind_daily_orders_clean =
let
    Source = Lakehouse.Contents(null),
    Workspace = Source{[workspaceName = "test-lab"]}[Data],
    Lakehouse = Workspace{[lakehouseName = "lh_northwind_bronze"]}[Data],
    FilesFolder = Lakehouse{[Id = "Files", ItemKind = "Folder"]}[Data],
    RawFolder = FilesFolder{[Name = "raw"]}[Data],
    OrdersFolder = RawFolder{[Name = "daily_orders"]}[Data],
    CsvFilesOnly = Table.SelectRows(OrdersFolder, each Text.EndsWith([Name], ".csv")),
    AddContent = Table.AddColumn(CsvFilesOnly, "Parsed", each Table.PromoteHeaders(Csv.Document([Content], [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]), [PromoteAllScalars = true])),
    Combined = Table.Combine(AddContent[Parsed]),
    AllText = Table.TransformColumnTypes(Combined, List.Transform(Table.ColumnNames(Combined), each {_, type text})),

    Trimmed = Table.TransformColumns(AllText, List.Transform(Table.ColumnNames(AllText), each {_, Text.Trim, type text})),
    StoreCased = Table.TransformColumns(Trimmed, {{"store_name", Text.Proper, type text}, {"product_name", Text.Proper, type text}}),
    ChannelCased = Table.TransformColumns(StoreCased, {{"channel", Text.Lower, type text}}),

    Typed = Table.TransformColumnTypes(ChannelCased, {{"store_id", Int64.Type}, {"quantity", Int64.Type}, {"unit_price", type number}, {"order_date", type date}}, "en-US"),
    NoErrors = Table.RemoveRowsWithErrors(Typed, {"store_id", "quantity", "unit_price", "order_date"}),
    HasDate = Table.SelectRows(NoErrors, each [order_date] <> null),
    PositiveQty = Table.SelectRows(HasDate, each [quantity] > 0),
    Deduped = Table.Distinct(PositiveQty, {"order_id"}),
    WithAmount = Table.AddColumn(Deduped, "line_amount", each [quantity] * [unit_price], type number),
    FinalTypes = Table.TransformColumnTypes(WithAmount, {{"line_amount", Currency.Type}})
in
    FinalTypes;
