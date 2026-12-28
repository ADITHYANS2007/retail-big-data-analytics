import streamlit as st
import pandas as pd
from pathlib import Path

st.set_page_config(
    page_title="Retail Big Data Analytics",
    page_icon="📊",
    layout="wide"
)

BASE_DIR = Path(__file__).parent
RESULTS_FILE = BASE_DIR / "results.txt"
SALES_FILE = BASE_DIR / "retail_sales.csv"


@st.cache_data
def load_mapreduce_results(path):
    country_data = []
    product_data = []
    product_revenue_data = []
    hour_data = []
    day_data = []
    total_revenue = 0
    total_transactions = 0

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.rstrip("\n")
            if not line:
                continue

            try:
                key, value = line.split("\t", 1)
                value = int(value)
            except ValueError:
                continue

            if key.startswith("COUNTRY|"):
                country_data.append([key.split("|", 1)[1], value])
            elif key.startswith("PRODUCT_REVENUE|"):
                product_revenue_data.append([key.split("|", 1)[1], value])
            elif key.startswith("PRODUCT|"):
                product_data.append([key.split("|", 1)[1], value])
            elif key.startswith("HOUR|"):
                hour_data.append([key.split("|", 1)[1], value])
            elif key.startswith("DAY|"):
                day_data.append([key.split("|", 1)[1], value])
            elif key == "TOTAL|Revenue":
                total_revenue = value
            elif key == "TOTAL|Transactions":
                total_transactions = value

    countries = pd.DataFrame(country_data, columns=["country", "revenue_pence"])
    products = pd.DataFrame(product_data, columns=["product_id", "quantity"])
    product_revenue = pd.DataFrame(
        product_revenue_data, columns=["product_id", "revenue_pence"]
    )
    hours = pd.DataFrame(hour_data, columns=["hour", "revenue_pence"])
    days = pd.DataFrame(day_data, columns=["date", "revenue_pence"])

    for frame in (countries, product_revenue, hours, days):
        if not frame.empty:
            frame["revenue_gbp"] = frame["revenue_pence"] / 100

    countries = countries.sort_values("revenue_gbp", ascending=False)
    products = products.sort_values("quantity", ascending=False)
    product_revenue = product_revenue.sort_values("revenue_gbp", ascending=False)
    hours = hours.sort_values("hour")
    days = days.sort_values("date")

    return (
        countries, products, product_revenue, hours, days,
        total_revenue, total_transactions
    )


@st.cache_data
def load_product_names(path):
    sales = pd.read_csv(
        path,
        dtype={"transaction_id": str, "product_id": str},
        usecols=["product_id", "product_name"],
        low_memory=False
    )
    return (
        sales.dropna(subset=["product_id", "product_name"])
        .drop_duplicates(subset=["product_id"])
    )


st.title("📊 Retail Big Data Analytics Dashboard")
st.caption("UCI Online Retail dataset | Hadoop HDFS | MapReduce aggregation")

missing_files = [
    name for name, path in (
        ("results.txt", RESULTS_FILE),
        ("retail_sales.csv", SALES_FILE)
    ) if not path.exists()
]

if missing_files:
    st.error(
        "Required data file(s) not found: "
        + ", ".join(missing_files)
        + ". Place both files in the same folder as app.py."
    )
    st.stop()

try:
    (
        countries, products, product_revenue, hours, days,
        total_revenue, total_transactions
    ) = load_mapreduce_results(RESULTS_FILE)

    product_names = load_product_names(SALES_FILE)
    products = products.merge(product_names, on="product_id", how="left")
    product_revenue = product_revenue.merge(
        product_names, on="product_id", how="left"
    )
except Exception as exc:
    st.error(f"Could not load the project data: {exc}")
    st.stop()

if countries.empty or products.empty or days.empty:
    st.error("The MapReduce results do not contain the expected analytics records.")
    st.stop()

products["product_name"] = products["product_name"].fillna(products["product_id"])
product_revenue["product_name"] = product_revenue["product_name"].fillna(
    product_revenue["product_id"]
)

days["previous_day_revenue"] = days["revenue_gbp"].shift(1)
previous = days["previous_day_revenue"]
days["drop_percent"] = 0.0
valid_previous = previous.notna() & (previous > 0)
days.loc[valid_previous, "drop_percent"] = (
    (previous[valid_previous] - days.loc[valid_previous, "revenue_gbp"])
    / previous[valid_previous] * 100
)
alerts = days[days["drop_percent"] >= 10].copy()

top_country = countries.iloc[0]
lowest_country = countries.iloc[-1]
top_product = products.iloc[0]
peak_hour = hours.loc[hours["revenue_pence"].idxmax()] if not hours.empty else None

st.subheader("Key performance indicators")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total revenue", f"£{total_revenue / 100:,.2f}")
c2.metric("Cleaned invoice lines", f"{total_transactions:,}")
c3.metric("Countries analysed", f"{len(countries):,}")
c4.metric("Products analysed", f"{len(products):,}")

st.divider()

st.subheader("Business highlights")
h1, h2, h3 = st.columns(3)
h1.metric("Highest-revenue country", str(top_country["country"]),
          f"£{top_country['revenue_gbp']:,.2f}")
h2.metric("Top-selling product", str(top_product["product_name"]),
          f"{int(top_product['quantity']):,} units")
if peak_hour is not None:
    h3.metric("Peak sales hour", f"{peak_hour['hour']}:00",
              f"£{peak_hour['revenue_gbp']:,.2f}")
else:
    h3.metric("Peak sales hour", "Not available")

st.divider()

left, right = st.columns(2)
with left:
    st.subheader("Top 10 countries by revenue")
    st.bar_chart(
        countries.head(10).set_index("country")["revenue_gbp"]
    )
with right:
    st.subheader("Top 10 products by quantity sold")
    st.bar_chart(
        products.head(10).sort_values("quantity").set_index("product_name")["quantity"]
    )

left, right = st.columns(2)
with left:
    st.subheader("Top 10 products by revenue")
    st.bar_chart(
        product_revenue.head(10).sort_values("revenue_gbp")
        .set_index("product_name")["revenue_gbp"]
    )
with right:
    st.subheader("Hourly sales revenue")
    st.line_chart(
        hours.set_index("hour")["revenue_gbp"]
    )

st.subheader("Daily sales revenue")
st.line_chart(
    days.set_index("date")["revenue_gbp"],
    y_label="Revenue (GBP)"
)

st.subheader("Country performance")
st.dataframe(
    countries[["country", "revenue_gbp"]].rename(
        columns={"revenue_gbp": "Revenue (GBP)"}
    ),
    use_container_width=True,
    hide_index=True
)

st.subheader("Daily sales-drop alerts")
st.write(
    f"{len(alerts)} day(s) show a revenue drop of 10% or more "
    "compared with the previous recorded sales day."
)
if alerts.empty:
    st.info("No daily sales-drop alerts were detected.")
else:
    st.dataframe(
        alerts[["date", "revenue_gbp", "previous_day_revenue", "drop_percent"]]
        .rename(columns={
            "date": "Date",
            "revenue_gbp": "Revenue (GBP)",
            "previous_day_revenue": "Previous day revenue (GBP)",
            "drop_percent": "Drop (%)"
        }),
        use_container_width=True,
        hide_index=True
    )

st.caption(
    "Data is generated from the completed Hadoop MapReduce output. "
    "Revenue is displayed in GBP; MapReduce aggregation uses integer pence."
)
