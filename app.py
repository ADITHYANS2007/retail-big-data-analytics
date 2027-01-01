import io
import json
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Retail Big Data Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BASE_DIR = Path(__file__).parent
DEFAULT_CSV = BASE_DIR / "retail_sales.csv"
RESULTS_FILE = BASE_DIR / "results.txt"

st.markdown(
    """
    <style>
    .stApp { background: linear-gradient(135deg, #eefaf5 0%, #f7fbf8 55%, #e7f7ef 100%); color: #173b2e !important; }
    [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"] { color: #173b2e !important; }
    [data-testid="stHeader"] { background: rgba(238,250,245,0.85); }
    .block-container { padding-top: 1.3rem; padding-bottom: 2rem; max-width: 1500px; }
    /* Light, readable controls even when the viewer's Streamlit theme is dark. */
    .stApp input, .stApp textarea, .stApp [data-baseweb="input"] input,
    .stApp [data-baseweb="textarea"] textarea, .stApp [data-baseweb="select"] > div {
        background-color: #ffffff !important; color: #173b2e !important;
        -webkit-text-fill-color: #173b2e !important; border-color: #b8d9c9 !important;
    }
    .stApp [data-testid="stNumberInput"] button { background: #e6f4ec !important; color: #145c43 !important; }
    .stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMetricLabel"], .stApp [data-testid="stMetricValue"],
    .stApp [data-testid="stMetricDelta"], .stApp label, .stApp p, .stApp h1,
    .stApp h2, .stApp h3, .stApp h4 { color: #173b2e !important; }
    .stApp div[data-testid="stButton"] button, .stApp div[data-testid="stDownloadButton"] button,
    .stApp button[kind="primary"] { color: #ffffff !important; }
    .stApp [data-testid="stTabs"] button { color: #145c43 !important; font-weight: 650; }
    div[data-testid="stMetric"] {
        background: rgba(255,255,255,0.88);
        border: 1px solid #cde9dc;
        border-top: 4px solid #15966d;
        padding: 15px 17px;
        border-radius: 15px;
        box-shadow: 0 5px 18px rgba(18, 110, 78, 0.06);
    }
    div[data-testid="stMetric"] label { color: #60766c; }
    .hero {
        background: rgba(255,255,255,0.86);
        border: 1px solid #cce8dc;
        border-radius: 18px;
        padding: 18px 22px;
        margin-bottom: 12px;
    }
    .small-note { color: #60766c; font-size: 0.9rem; }
    div.stButton > button[kind="primary"], div.stDownloadButton > button {
        background: #078b64; color: white; border: 0; border-radius: 10px;
        font-weight: 650;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
      <h1 style="color:#075c43;margin:0;">🟩 Retail Big Data Analytics</h1>
      <div class="small-note">Use Case · Apache Hadoop HDFS · Streaming MapReduce · Interactive Python BI Dashboard</div>
    </div>
    """,
    unsafe_allow_html=True,
)

@st.cache_data(show_spinner="Loading and validating the retail dataset...")
def load_sales(path_or_bytes, source_name):
    if isinstance(path_or_bytes, bytes):
        data = pd.read_csv(io.BytesIO(path_or_bytes), low_memory=False)
    else:
        data = pd.read_csv(path_or_bytes, low_memory=False)

    required = {
        "transaction_id", "country", "product_id", "product_name",
        "quantity", "unit_price_pence", "timestamp"
    }
    missing = required.difference(data.columns)
    if missing:
        raise ValueError("CSV is missing required columns: " + ", ".join(sorted(missing)))

    data = data.copy()
    data["quantity"] = pd.to_numeric(data["quantity"], errors="coerce")
    data["unit_price_pence"] = pd.to_numeric(data["unit_price_pence"], errors="coerce")
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce")
    data = data.dropna(subset=[
        "country", "product_id", "quantity", "unit_price_pence", "timestamp"
    ])
    data = data[(data["quantity"] > 0) & (data["unit_price_pence"] > 0)]
    data["country"] = data["country"].astype(str)
    data["product_id"] = data["product_id"].astype(str)
    data["product_name"] = data["product_name"].fillna(data["product_id"]).astype(str)
    data["date"] = data["timestamp"].dt.strftime("%Y-%m-%d")
    data["hour"] = data["timestamp"].dt.hour
    return data.reset_index(drop=True)


@st.cache_data
def load_hadoop_baseline(path):
    totals = {}
    if not Path(path).exists():
        return totals
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if "\t" not in line:
                continue
            key, value = line.rstrip("\n").split("\t", 1)
            if key in ("TOTAL|Revenue", "TOTAL|Transactions"):
                try:
                    totals[key] = int(value)
                except ValueError:
                    pass
    return totals


def analyse(data, params):
    work = data.copy()

    unique_dates = sorted(work["date"].unique())
    keep_days = min(int(params["days"]), len(unique_dates))
    allowed_dates = set(unique_dates[-keep_days:])
    work = work[work["date"].isin(allowed_dates)]

    requested_rows = min(int(params["rows"]), len(work))
    if requested_rows < len(work):
        work = work.sample(n=requested_rows, random_state=int(params["seed"]))

    work = work.copy()
    work["quantity_used"] = work["quantity"].clip(upper=int(params["max_qty"]))
    work["revenue_pence"] = (
        work["quantity_used"] * work["unit_price_pence"] * float(params["price_scale"]) / 100.0
    )
    work["revenue_gbp"] = work["revenue_pence"] / 100.0

    countries = (
        work.groupby("country", as_index=False)["revenue_gbp"]
        .sum().sort_values("revenue_gbp", ascending=False)
    )
    products = (
        work.groupby(["product_id", "product_name"], as_index=False)
        .agg(quantity=("quantity_used", "sum"), revenue_gbp=("revenue_gbp", "sum"))
        .sort_values("quantity", ascending=False)
    )
    hourly = (
        work.groupby("hour", as_index=False)["revenue_gbp"]
        .sum().sort_values("hour")
    )
    daily = (
        work.groupby("date", as_index=False)["revenue_gbp"]
        .sum().sort_values("date")
    )
    daily["previous_day_revenue_gbp"] = daily["revenue_gbp"].shift(1)
    daily["drop_percent"] = 0.0
    valid = daily["previous_day_revenue_gbp"].notna() & (daily["previous_day_revenue_gbp"] > 0)
    daily.loc[valid, "drop_percent"] = (
        (daily.loc[valid, "previous_day_revenue_gbp"] - daily.loc[valid, "revenue_gbp"])
        / daily.loc[valid, "previous_day_revenue_gbp"] * 100
    )
    alerts = daily[daily["drop_percent"] >= float(params["alert"])].copy()

    summary = {
        "Revenue (GBP)": float(work["revenue_gbp"].sum()),
        "Analysed invoice lines": int(len(work)),
        "Countries analysed": int(work["country"].nunique()),
        "Products analysed": int(work["product_id"].nunique()),
        "Top country": str(countries.iloc[0]["country"]) if not countries.empty else "N/A",
        "Top product": str(products.iloc[0]["product_name"]) if not products.empty else "N/A",
        "Top product units": int(products.iloc[0]["quantity"]) if not products.empty else 0,
        "Peak sales hour": (
            f'{int(hourly.loc[hourly["revenue_gbp"].idxmax(), "hour"]):02d}:00'
            if not hourly.empty else "N/A"
        ),
        "Sales-drop alerts": int(len(alerts)),
    }
    return work, countries, products, hourly, daily, alerts, summary


def money(value):
    return f"£{value:,.2f}"


def make_report_zip(countries, products, hourly, daily, alerts, summary, params):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        tables = {
            "summary.csv": pd.DataFrame([summary]),
            "country_revenue.csv": countries,
            "product_performance.csv": products,
            "hourly_revenue.csv": hourly,
            "daily_sales.csv": daily,
            "sales_drop_alerts.csv": alerts,
        }
        for filename, frame in tables.items():
            zf.writestr(filename, frame.to_csv(index=False).encode("utf-8-sig"))
        zf.writestr(
            "simulation_parameters.json",
            json.dumps(params, indent=2).encode("utf-8"),
        )

        chart_specs = [
            (countries.head(10).sort_values("revenue_gbp"), "country_revenue.png",
             "Top 10 countries by revenue", "Revenue (GBP)", "country", "revenue_gbp"),
            (products.head(10).sort_values("quantity"), "top_products.png",
             "Top 10 products by quantity", "Units", "product_name", "quantity"),
            (hourly, "hourly_revenue.png", "Hourly sales revenue",
             "Revenue (GBP)", "hour", "revenue_gbp"),
            (daily, "daily_sales.png", "Daily sales revenue",
             "Revenue (GBP)", "date", "revenue_gbp"),
        ]
        for frame, filename, title, ylabel, xcol, ycol in chart_specs:
            fig, ax = plt.subplots(figsize=(9, 4.5))
            if not frame.empty:
                if filename in ("hourly_revenue.png", "daily_sales.png"):
                    ax.plot(frame[xcol].astype(str), frame[ycol], marker="o")
                else:
                    ax.bar(frame[xcol].astype(str), frame[ycol])
                ax.tick_params(axis="x", labelrotation=35)
            ax.set_title(title)
            ax.set_ylabel(ylabel)
            fig.tight_layout()
            image_buffer = io.BytesIO()
            fig.savefig(image_buffer, format="png", dpi=150)
            plt.close(fig)
            zf.writestr(filename, image_buffer.getvalue())
    buffer.seek(0)
    return buffer.getvalue()


# Load the source data or allow the user to upload a replacement CSV.
with st.expander("📁 Dataset source", expanded=False):
    uploaded = st.file_uploader(
        "Optional: upload another cleaned retail CSV",
        type=["csv"],
        help="The CSV must contain transaction_id, country, product_id, product_name, quantity, unit_price_pence and timestamp.",
    )

try:
    if uploaded is not None:
        raw = load_sales(uploaded.getvalue(), uploaded.name)
        source_label = f"Uploaded file: {uploaded.name}"
    else:
        if not DEFAULT_CSV.exists():
            st.error("retail_sales.csv was not found beside app.py. Add it to the GitHub repository.")
            st.stop()
        raw = load_sales(str(DEFAULT_CSV), DEFAULT_CSV.name)
        source_label = "UCI Online Retail cleaned dataset"
except Exception as exc:
    st.error(f"Could not load the dataset: {exc}")
    st.stop()

if raw.empty:
    st.error("The selected CSV has no valid retail rows.")
    st.stop()

max_days = int(raw["date"].nunique())
max_rows = int(len(raw))
max_qty_available = max(1, int(raw["quantity"].max()))

defaults = {
    "rows": max_rows,
    "days": max_days,
    "max_qty": max_qty_available,
    "price_scale": 100,
    "alert": 10,
    "seed": 42,
}
if "active_params" not in st.session_state:
    st.session_state["active_params"] = defaults.copy()
active = st.session_state["active_params"]

st.subheader("⚙️ Simulation parameters")
st.caption("Change the controls and select Run analysis. The charts, KPIs and downloadable report will update together.")
with st.form("simulation_controls"):
    a, b, c = st.columns(3)
    with a:
        rows_value = st.slider(
            "Invoice lines to analyse", 1000, max_rows,
            min(max_rows, max(1000, int(active["rows"]))),
            step=max(1, min(10000, max_rows // 100)),
        )
        days_value = st.slider(
            "Days to include", 1, max_days,
            min(max_days, max(1, int(active["days"]))),
        )
    with b:
        scale_value = st.slider("Price scale (%)", 50, 200, int(active["price_scale"]), 5)
        qty_value = st.slider(
            "Maximum quantity per line", 1, max_qty_available,
            min(max_qty_available, max(1, int(active["max_qty"]))),
        )
    with c:
        alert_value = st.slider("Sales-drop alert threshold (%)", 1, 50, int(active["alert"]))
        seed_value = st.number_input("Random seed", min_value=0, max_value=999999, value=int(active["seed"]), step=1)
    run = st.form_submit_button("▶ Run analysis", type="primary", use_container_width=True)

if run:
    st.session_state["active_params"] = {
        "rows": int(rows_value),
        "days": int(days_value),
        "max_qty": int(qty_value),
        "price_scale": int(scale_value),
        "alert": int(alert_value),
        "seed": int(seed_value),
    }
    st.rerun()

params = st.session_state["active_params"]
work, countries, products, hourly, daily, alerts, summary = analyse(raw, params)
baseline = load_hadoop_baseline(RESULTS_FILE)
is_default_run = (
    params["rows"] == max_rows and params["days"] == max_days
    and params["max_qty"] == max_qty_available
    and params["price_scale"] == 100
)
baseline_matches = (
    is_default_run
    and baseline.get("TOTAL|Transactions") == summary["Analysed invoice lines"]
    and baseline.get("TOTAL|Revenue") is not None
    and round(summary["Revenue (GBP)"] * 100) == baseline.get("TOTAL|Revenue")
)

status_text = "Hadoop baseline matches" if baseline_matches else "Interactive analysis"
st.markdown(
    f'<div class="small-note">🟢 {status_text} · {source_label} · {summary["Analysed invoice lines"]:,} rows currently analysed</div>',
    unsafe_allow_html=True,
)

report_bytes = make_report_zip(countries, products, hourly, daily, alerts, summary, params)
top_country = countries.iloc[0] if not countries.empty else None
lowest_country = countries.iloc[-1] if not countries.empty else None
top_product = products.iloc[0] if not products.empty else None
peak_hour = hourly.loc[hourly["revenue_gbp"].idxmax()] if not hourly.empty else None

header_left, header_right = st.columns([4, 1])
with header_left:
    st.markdown("### 📈 Retail performance overview")
with header_right:
    st.download_button(
        "⬇ Download report",
        data=report_bytes,
        file_name="retail_big_data_analytics_report.zip",
        mime="application/zip",
        use_container_width=True,
    )

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total revenue", money(summary["Revenue (GBP)"]))
m2.metric("Invoice lines", f'{summary["Analysed invoice lines"]:,}')
m3.metric("Countries", f'{summary["Countries analysed"]:,}')
m4.metric("Products", f'{summary["Products analysed"]:,}')

h1, h2, h3 = st.columns(3)
h1.metric(
    "Highest-revenue country",
    summary["Top country"],
    money(float(top_country["revenue_gbp"])) if top_country is not None else None,
)
h2.metric(
    "Top-selling product",
    str(top_product["product_name"]) if top_product is not None else "N/A",
    f'{int(top_product["quantity"]):,} units' if top_product is not None else None,
)
h3.metric(
    "Peak sales hour",
    summary["Peak sales hour"],
    money(float(peak_hour["revenue_gbp"])) if peak_hour is not None else None,
)

tab_overview, tab_detail, tab_trends, tab_explorer, tab_decisions = st.tabs([
    "📊 Overview", "🌍 Countries & Products", "📅 Trends & Alerts", "🔎 Data Explorer", "💡 Business Decisions"
])

with tab_overview:
    left, right = st.columns(2)
    with left:
        st.markdown("#### Top 10 countries by revenue")
        st.bar_chart(countries.head(10).set_index("country")["revenue_gbp"])
    with right:
        st.markdown("#### Top 10 products by quantity")
        st.bar_chart(
            products.head(10).sort_values("quantity")
            .set_index("product_name")["quantity"]
        )
    left, right = st.columns(2)
    with left:
        st.markdown("#### Top 10 products by revenue")
        st.bar_chart(
            products.sort_values("revenue_gbp", ascending=False).head(10)
            .sort_values("revenue_gbp").set_index("product_name")["revenue_gbp"]
        )
    with right:
        st.markdown("#### Hourly sales revenue")
        st.line_chart(hourly.set_index("hour")["revenue_gbp"])
    st.markdown("#### Daily sales revenue")
    st.line_chart(daily.set_index("date")["revenue_gbp"])

with tab_detail:
    st.markdown("#### Explore country and product performance")
    country_options = sorted(countries["country"].dropna().unique().tolist())
    selected_countries = st.multiselect(
        "Filter countries", country_options, default=country_options,
        key="detail_country_filter", help="Select one or more countries to narrow the table and chart."
    )
    country_view = countries[countries["country"].isin(selected_countries)]
    show_top = st.selectbox("Countries to display", [5, 10, 20, 50, "All"], index=1, key="country_top_n")
    country_chart_data = country_view if show_top == "All" else country_view.head(int(show_top))
    st.bar_chart(country_chart_data.set_index("country")["revenue_gbp"])
    st.dataframe(country_view, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇ Download filtered country CSV", country_view.to_csv(index=False).encode("utf-8-sig"),
        "filtered_country_revenue.csv", "text/csv", key="filtered_country_csv"
    )

    st.divider()
    product_query = st.text_input("Search product name or ID", placeholder="e.g. paper craft or 23843", key="product_search")
    product_view = products.copy()
    if product_query.strip():
        query = product_query.strip().casefold()
        product_view = product_view[
            product_view["product_name"].str.casefold().str.contains(query, na=False)
            | product_view["product_id"].str.casefold().str.contains(query, na=False)
        ]
    product_limit = st.selectbox("Product rows to show", [10, 25, 50, 100, "All"], index=2, key="product_limit")
    shown_products = product_view if product_limit == "All" else product_view.head(int(product_limit))
    st.dataframe(shown_products, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇ Download filtered product CSV", product_view.to_csv(index=False).encode("utf-8-sig"),
        "filtered_product_performance.csv", "text/csv", key="filtered_product_csv"
    )

with tab_trends:
    st.markdown("#### Daily sales trend")
    st.line_chart(daily.set_index("date")["revenue_gbp"])
    st.markdown(f'#### Sales-drop alerts · threshold {params["alert"]}%')
    if alerts.empty:
        st.success("No daily sales drop reached the selected threshold.")
    else:
        st.warning(f'{len(alerts)} day(s) reached the selected sales-drop threshold.')
        st.dataframe(alerts, use_container_width=True, hide_index=True)
    st.download_button(
        "Download daily sales and alerts",
        pd.concat(
            [daily.assign(record_type="daily_sales"),
             alerts.assign(record_type="sales_drop_alert")],
            ignore_index=True,
        ).to_csv(index=False).encode("utf-8-sig"),
        "daily_sales_and_alerts.csv",
        "text/csv",
    )

with tab_explorer:
    st.markdown("#### Filter the cleaned transaction-level dataset")
    st.caption("These filters affect the explorer preview and its download. Use the simulation controls above to recalculate the dashboard KPIs and charts.")
    date_values = pd.to_datetime(work["date"], errors="coerce").dropna()
    min_date = date_values.min().date()
    max_date = date_values.max().date()
    date_range = st.date_input(
        "Transaction date range", value=(min_date, max_date), min_value=min_date,
        max_value=max_date, key="explorer_date_range"
    )
    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
        explorer_countries = st.multiselect(
            "Countries", sorted(work["country"].unique().tolist()),
            default=sorted(work["country"].unique().tolist()), key="explorer_countries"
        )
    with exp_col2:
        explorer_search = st.text_input("Product search", placeholder="Search product name or ID", key="explorer_product_search")

    filtered = work.copy()
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        start_date, end_date = date_range
        filtered_dates = pd.to_datetime(filtered["date"])
        filtered = filtered[(filtered_dates.dt.date >= start_date) & (filtered_dates.dt.date <= end_date)]
    if explorer_countries:
        filtered = filtered[filtered["country"].isin(explorer_countries)]
    else:
        filtered = filtered.iloc[0:0]
    if explorer_search.strip():
        q = explorer_search.strip().casefold()
        filtered = filtered[
            filtered["product_name"].str.casefold().str.contains(q, na=False)
            | filtered["product_id"].str.casefold().str.contains(q, na=False)
        ]
    e1, e2, e3 = st.columns(3)
    e1.metric("Filtered invoice lines", f"{len(filtered):,}")
    e2.metric("Filtered revenue", money(float(filtered["revenue_gbp"].sum())))
    e3.metric("Countries in view", f"{filtered['country'].nunique():,}")
    st.dataframe(
        filtered[["transaction_id", "country", "product_id", "product_name", "quantity_used", "revenue_gbp", "timestamp"]].head(500),
        use_container_width=True, hide_index=True
    )
    st.caption("Preview is limited to the first 500 matching rows for performance. The CSV download includes every matching row.")
    st.download_button(
        "⬇ Download all filtered transactions", filtered.to_csv(index=False).encode("utf-8-sig"),
        "filtered_retail_transactions.csv", "text/csv", key="explorer_download"
    )

with tab_decisions:
    st.markdown("#### Suggested business actions from the current analysis")
    if top_country is not None:
        st.write(
            f"• **Market focus:** {top_country['country']} has the highest observed revenue. "
            "Review its product mix and customer demand before reallocating resources."
        )
    if lowest_country is not None:
        st.write(
            f"• **Market review:** {lowest_country['country']} has the lowest observed revenue. "
            "Investigate market size, customer demand and operating factors before taking action."
        )
    if top_product is not None:
        st.write(
            f"• **Product planning:** {top_product['product_name']} leads by quantity. "
            "Check inventory and repeat-purchase patterns before changing stock orders."
        )
    st.write(
        "• **Staffing:** Use the peak sales hour as one input when reviewing staffing schedules."
    )
    if not alerts.empty:
        st.write(
            f"• **Sales monitoring:** Investigate the {len(alerts)} day(s) that crossed the "
            f'{params["alert"]}% decline threshold. An alert is a signal to investigate, not proof of a cause.'
        )
    else:
        st.write("• **Sales monitoring:** No daily drop crossed the selected alert threshold.")

with st.expander("ℹ️ Hadoop and data notes"):
    st.write(
        "The original Hadoop Streaming output is retained in results.txt as the project baseline. "
        "Interactive parameter changes are recalculated from the cleaned CSV using pandas in this "
        "Streamlit app; the hosted Streamlit service does not start your Windows Hadoop cluster."
    )
    if baseline:
        st.write("Stored Hadoop totals:", baseline)
    st.write(
        "The dataset contains invoice lines. It does not contain a store identifier or product "
        "category column, so the dashboard reports countries and products rather than inventing stores or categories."
    )
    st.write("Current simulation parameters:", params)

st.caption(
    "Revenue is calculated from quantity × unit price. Displayed currency is GBP; "
    "the source unit_price_pence is stored in pence."
)
