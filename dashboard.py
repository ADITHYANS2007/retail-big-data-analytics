
import pandas as pd
import matplotlib.pyplot as plt
import os

# --------------------------------
# 1. Create output folder
# --------------------------------

os.makedirs("reports", exist_ok=True)

# --------------------------------
# 2. Read MapReduce results
# --------------------------------

country_data = []
product_data = []
product_revenue_data = []
hour_data = []
day_data = []

total_revenue = 0
total_transactions = 0

with open("results.txt", "r", encoding="utf-8") as file:

    for line in file:

        key, value = line.strip().split("\t")

        value = int(value)

        if key.startswith("COUNTRY|"):
            country = key.split("|", 1)[1]
            country_data.append([country, value])

        elif key.startswith("PRODUCT_REVENUE|"):
            product = key.split("|", 1)[1]
            product_revenue_data.append([product, value])

        elif key.startswith("PRODUCT|"):
            product = key.split("|", 1)[1]
            product_data.append([product, value])

        elif key.startswith("HOUR|"):
            hour = key.split("|", 1)[1]
            hour_data.append([hour, value])

        elif key.startswith("DAY|"):
            day = key.split("|", 1)[1]
            day_data.append([day, value])

        elif key == "TOTAL|Revenue":
            total_revenue = value

        elif key == "TOTAL|Transactions":
            total_transactions = value


# --------------------------------
# 3. Convert results into DataFrames
# --------------------------------

countries = pd.DataFrame(
    country_data,
    columns=["country", "revenue_pence"]
)

products = pd.DataFrame(
    product_data,
    columns=["product_id", "quantity"]
)

product_revenue = pd.DataFrame(
    product_revenue_data,
    columns=["product_id", "revenue_pence"]
)

hours = pd.DataFrame(
    hour_data,
    columns=["hour", "revenue_pence"]
)

days = pd.DataFrame(
    day_data,
    columns=["date", "revenue_pence"]
)

# --------------------------------
# 4. Convert pence into GBP
# --------------------------------

countries["revenue_gbp"] = countries["revenue_pence"] / 100

product_revenue["revenue_gbp"] = (
    product_revenue["revenue_pence"] / 100
)

hours["revenue_gbp"] = hours["revenue_pence"] / 100

days["revenue_gbp"] = days["revenue_pence"] / 100

# --------------------------------
# 5. Add product names
# --------------------------------

sales = pd.read_csv(
    "retail_sales.csv",
    dtype={"transaction_id": str, "product_id": str},
    low_memory=False
)

product_names = (
    sales.groupby("product_id")["product_name"]
    .first()
    .reset_index()
)

products = products.merge(
    product_names,
    on="product_id",
    how="left"
)

product_revenue = product_revenue.merge(
    product_names,
    on="product_id",
    how="left"
)

# --------------------------------
# 6. Sort data
# --------------------------------

countries = countries.sort_values(
    "revenue_gbp",
    ascending=False
)

products = products.sort_values(
    "quantity",
    ascending=False
)

product_revenue = product_revenue.sort_values(
    "revenue_gbp",
    ascending=False
)

hours = hours.sort_values("hour")

days = days.sort_values("date")

# --------------------------------
# 7. Create CSV reports
# --------------------------------

countries.head(10).to_csv(
    "reports/top_countries.csv",
    index=False
)

countries.tail(10).sort_values(
    "revenue_gbp"
).to_csv(
    "reports/bottom_countries.csv",
    index=False
)

products.head(10).to_csv(
    "reports/top_products.csv",
    index=False
)

days.to_csv(
    "reports/daily_sales.csv",
    index=False
)

# --------------------------------
# 8. Detect daily sales drops
# --------------------------------

days["previous_day_revenue"] = (
    days["revenue_gbp"].shift(1)
)

days["drop_percent"] = (
    (days["previous_day_revenue"] - days["revenue_gbp"])
    / days["previous_day_revenue"] * 100
)

alerts = days[
    days["drop_percent"] >= 10
].copy()

alerts.to_csv(
    "reports/sales_alerts.csv",
    index=False
)

# --------------------------------
# 9. Chart 1: Country Revenue
# --------------------------------

plt.figure(figsize=(12, 6))

plt.bar(
    countries.head(10)["country"],
    countries.head(10)["revenue_gbp"]
)

plt.title("Top 10 Countries by Revenue")
plt.xlabel("Country")
plt.ylabel("Revenue (GBP)")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()

plt.savefig("reports/country_revenue.png")
plt.close()

# --------------------------------
# 10. Chart 2: Top Selling Products
# --------------------------------

top_products = products.head(10).sort_values("quantity")

plt.figure(figsize=(12, 6))

plt.barh(
    top_products["product_name"],
    top_products["quantity"]
)

plt.title("Top 10 Products by Quantity Sold")
plt.xlabel("Quantity Sold")
plt.ylabel("Product")

plt.tight_layout()

plt.savefig("reports/top_products.png")
plt.close()

# --------------------------------
# 11. Chart 3: Product Revenue
# --------------------------------

top_revenue_products = (
    product_revenue.head(10).sort_values("revenue_gbp")
)

plt.figure(figsize=(12, 6))

plt.barh(
    top_revenue_products["product_id"],
    top_revenue_products["revenue_gbp"]
)

plt.title("Top 10 Products by Revenue")
plt.xlabel("Revenue (GBP)")
plt.ylabel("Product ID")

plt.tight_layout()

plt.savefig("reports/product_revenue.png")
plt.close()

# --------------------------------
# 12. Chart 4: Hourly Sales
# --------------------------------

plt.figure(figsize=(10, 6))

plt.plot(
    hours["hour"],
    hours["revenue_gbp"],
    marker="o"
)

plt.title("Hourly Sales Revenue")
plt.xlabel("Hour")
plt.ylabel("Revenue (GBP)")
plt.grid(True)

plt.tight_layout()

plt.savefig("reports/hourly_sales.png")
plt.close()

# --------------------------------
# 13. Chart 5: Daily Sales
# --------------------------------

plt.figure(figsize=(14, 6))

plt.plot(
    days["date"],
    days["revenue_gbp"],
    marker="o"
)

plt.title("Daily Sales Revenue")
plt.xlabel("Date")
plt.ylabel("Revenue (GBP)")
plt.xticks(rotation=45)

plt.tight_layout()

plt.savefig("reports/daily_sales.png")
plt.close()

# --------------------------------
# 14. Display final results
# --------------------------------

print("\n========== RETAIL ANALYTICS DASHBOARD ==========")

print("\nTotal transaction lines:", total_transactions)

print(
    "Total revenue: GBP",
    round(total_revenue / 100, 2)
)

print("\nHighest revenue country:")
print(countries.head(1))

print("\nLowest revenue country:")
print(countries.tail(1))

print("\nTop selling product:")
print(products.head(1))

print("\nPeak sales hour:")
print(hours.sort_values(
    "revenue_pence",
    ascending=False
).head(1))

print("\nDaily sales alerts (10% or more drop):")
print(len(alerts))

print("\nDashboard generated successfully!")

print("\nCharts and CSV reports saved inside reports folder.")
