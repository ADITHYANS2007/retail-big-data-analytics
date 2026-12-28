
import pandas as pd
import os

# 1. Read the original Excel dataset
df = pd.read_excel("Online Retail.xlsx")

print("Original dataset shape:", df.shape)

# 2. Remove exact duplicate rows
df = df.drop_duplicates()

# 3. Remove cancelled invoices
df = df[~df["InvoiceNo"].astype(str).str.startswith("C")]

# 4. Remove rows with missing required values
df = df.dropna(
    subset=[
        "InvoiceNo",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "UnitPrice",
        "Country"
    ]
)

# 5. Keep only positive quantities and prices
df = df[
    (df["Quantity"] > 0) &
    (df["UnitPrice"] > 0)
]

# 6. Convert invoice date into datetime format
df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"],
    errors="coerce"
)

df = df.dropna(subset=["InvoiceDate"])

# 7. Convert price from GBP to pence
df["unit_price_pence"] = (
    df["UnitPrice"] * 100
).round().astype(int)

# 8. Create the cleaned dataset
cleaned = pd.DataFrame()

cleaned["transaction_id"] = df["InvoiceNo"].astype(str)
cleaned["country"] = df["Country"].astype(str)
cleaned["product_id"] = df["StockCode"].astype(str)
cleaned["product_name"] = df["Description"].astype(str)
cleaned["quantity"] = df["Quantity"].astype(int)
cleaned["unit_price_pence"] = df["unit_price_pence"]
cleaned["timestamp"] = df["InvoiceDate"].dt.strftime(
    "%Y-%m-%d %H:%M:%S"
)

# 9. Save as CSV
cleaned.to_csv(
    "retail_sales.csv",
    index=False
)

# 10. Display results
print("\nPreprocessing completed successfully!")
print("Cleaned dataset shape:", cleaned.shape)
print("Total transaction lines:", len(cleaned))
print("\nFirst 5 records:")
print(cleaned.head())

print("\nCSV file saved as retail_sales.csv")
