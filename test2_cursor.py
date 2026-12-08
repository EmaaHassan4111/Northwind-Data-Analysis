# ==============================================================================
# DAY 2: End-to-End Database Discovery, Analytics & HTML Report Generation
# ==============================================================================
#
# [INSTRUCTOR STORYLINE - START WITH THE END GOAL]:
# "Before writing a single line of SQL or Python, a real data analyst always
#  starts by asking: 'What does the final report look like for the manager?'
#
#  OUR FINAL GOAL (Simple HTML Executive Report):
#  We want to deliver a clean web page (northwind_report.html) showing:
#    1. Top KPI Cards: Total Net Revenue, Total Orders, Average Order Value (AOV).
#    2. Revenue by Product Category (Table + Chart).
#    3. Top 5 Countries by Sales (Table).
#    4. Top 3 Performing Employees (Table).
#
#  Now let's work backwards: How do we explore the 'northwind_psql' database,
#  find which tables hold those columns, join them, verify every step with
#  print statements, and generate the HTML report?"
# ==============================================================================

import base64
from io import BytesIO
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import psycopg2

# ------------------------------------------------------------------------------
# STEP 1: Connect to PostgreSQL (northwind_psql)
# ------------------------------------------------------------------------------
DB_USER = "postgres"
DB_PASS = "YOUR_PASSWORD"     # <-- REPLACE WITH YOUR POSTGRESQL PASSWORD
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "mydb"

# No connection string and no SQLAlchemy engine here:
# we open a direct psycopg2 connection and talk to the database through a CURSOR.
conn = psycopg2.connect(
    host=DB_HOST,
    port=DB_PORT,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASS,
)


def run_query(sql):
    """Send a SQL query through a cursor and return the result as a DataFrame."""
    with conn.cursor() as cur:
        cur.execute(sql)                              # 1) send the query
        columns = [col[0] for col in cur.description]  # 2) column names
        rows = cur.fetchall()                         # 3) fetch all rows
    return pd.DataFrame(rows, columns=columns)


print("=" * 70)
print("STEP 1: CONNECTION CHECK")
print("=" * 70)
with conn.cursor() as cur:
    cur.execute("SELECT version();")
    db_version = cur.fetchone()[0]
    print("Connected to:", db_version.split(",")[0])


# ------------------------------------------------------------------------------
# STEP 2: Database Discovery - How to Open & Inspect Every Table for Columns
# ------------------------------------------------------------------------------
# [What the code does]: Queries PostgreSQL's built-in 'information_schema' to list
#   every table and every column name + data type inside 'northwind_psql'.
# [Analytical Thinking]: When you join a new company, nobody hands you a map.
#   You inspect the schema first to locate where 'prices', 'dates', 'countries',
#   and 'categories' live, and find the ID columns that connect them.

print("\n" + "=" * 70)
print("STEP 2: DISCOVERING ALL TABLES & COLUMNS IN 'northwind_psql'")
print("=" * 70)

schema_query = """
SELECT 
    table_name, 
    column_name, 
    data_type
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
"""
df_schema = run_query(schema_query)
# print("=" * 70)
# print(df_schema)
# print("=" * 70)


print("----------------------------------------------------")
# Print all available table names
all_tables = df_schema['table_name'].unique()
print(f"Total Tables Found ({len(all_tables)}): {list(all_tables)}\n")

# Print columns for the key tables we need for our report
target_tables = ['orders', 'order_details', 'products', 'categories', 'customers', 'employees']
for tbl in target_tables:
    cols = df_schema[df_schema['table_name'] == tbl][['column_name', 'data_type']]
    col_list = [f"{row.column_name} ({row.data_type})" for _, row in cols.iterrows()]
    print(f"Table [{tbl}]: {', '.join(col_list)}")
print("----------------------------------------------------")

# [Instructor Highlight for Students]:
# Look at the output above and trace the keys (the bridges between tables):
# - orders.order_id        <---> order_details.order_id
# - order_details.product_id <---> products.product_id
# - products.category_id   <---> categories.category_id
# - orders.customer_id     <---> customers.customer_id
# - orders.employee_id     <---> employees.employee_id


# ------------------------------------------------------------------------------
# STEP 3: Pull & Combine the Required Columns via SQL JOIN
# ------------------------------------------------------------------------------
# [What the code does]: Joins the 6 tables and calculates 'net_revenue' per line item.
# [Analytical Thinking]: Let PostgreSQL do the heavy lifting of joining tables,
#   and bring only the clean analytical columns into Python.

print("\n" + "=" * 70)
print("STEP 3: FETCHING JOINED DATA FOR ANALYTICS")
print("=" * 70)

analytical_query = """
SELECT 
    o.order_id,
    o.order_date,
    c.company_name AS customer,
    c.country AS country,
    e.first_name || ' ' || e.last_name AS employee_name,
    cat.category_name,
    p.product_name,
    od.unit_price,
    od.quantity,
    od.discount,
    ROUND((od.unit_price * od.quantity * (1 - od.discount))::numeric, 2) AS net_revenue
FROM public.orders o
JOIN public.order_details od ON o.order_id = od.order_id
JOIN public.products p       ON od.product_id = p.product_id
JOIN public.categories cat   ON p.category_id = cat.category_id
JOIN public.customers c      ON o.customer_id = c.customer_id
JOIN public.employees e      ON o.employee_id = e.employee_id;
"""

df = run_query(analytical_query)

# psycopg2 returns PostgreSQL numeric values as Decimal -> convert to float for pandas math
for col in ['unit_price', 'discount', 'net_revenue']:
    df[col] = df[col].astype(float)

# Print 1: Shape (How many rows and columns did we get?)
print(f"1) Dataset Shape: {df.shape[0]} rows x {df.shape[1]} columns")

# Print 2: First 5 rows (Does the joined data look right?)
print("\n2) Sample 5 Rows:")
print(df[['order_id', 'order_date', 'country', 'category_name', 'net_revenue']].head())

# Print 3: Data Quality Check (Are there any missing values?)
print("\n3) Missing Values per Column:")
print(df.isnull().sum()[df.isnull().sum() > 0] if df.isnull().sum().sum() > 0 else "Zero missing values!")


# ------------------------------------------------------------------------------
# STEP 4: Compute Executive KPIs & Group Aggregations (With Print Checks)
# ------------------------------------------------------------------------------
print("\n" + "=" * 70)
print("STEP 4: COMPUTING REPORT METRICS & AGGREGATIONS")
print("=" * 70)

# 4a. Headline KPIs
total_revenue = df['net_revenue'].sum()
total_orders = df['order_id'].nunique()
avg_order_value = total_revenue / total_orders
total_items_sold = df['quantity'].sum()

print(f"KPI 1 - Total Net Revenue   : ${total_revenue:,.2f}")
print(f"KPI 2 - Total Unique Orders : {total_orders:,}")
print(f"KPI 3 - Average Order Value : ${avg_order_value:,.2f}")
print(f"KPI 4 - Total Units Sold    : {total_items_sold:,}")

# 4b. Aggregation 1: Revenue & Orders by Category
cat_summary = (
    df.groupby('category_name', as_index=False)
    .agg(
        total_orders=('order_id', 'nunique'),
        units_sold=('quantity', 'sum'),
        net_revenue=('net_revenue', 'sum')
    )
    .sort_values(by='net_revenue', ascending=False)
)
cat_summary['revenue_share_%'] = (cat_summary['net_revenue'] / total_revenue * 100).round(1)

print("\n--- Table 1: Performance by Product Category ---")
print(cat_summary.to_string(index=False))

# 4c. Aggregation 2: Top 5 Countries by Revenue
country_summary = (
    df.groupby('country', as_index=False)
    .agg(
        total_orders=('order_id', 'nunique'),
        net_revenue=('net_revenue', 'sum')
    )
    .sort_values(by='net_revenue', ascending=False)
    .head(5)
)

print("\n--- Table 2: Top 5 Countries by Revenue ---")
print(country_summary.to_string(index=False))

# 4d. Aggregation 3: Top 3 Employees by Sales
emp_summary = (
    df.groupby('employee_name', as_index=False)
    .agg(
        orders_handled=('order_id', 'nunique'),
        net_revenue=('net_revenue', 'sum')
    )
    .sort_values(by='net_revenue', ascending=False)
    .head(3)
)

print("\n--- Table 3: Top 3 Performing Employees ---")
print(emp_summary.to_string(index=False))


# ------------------------------------------------------------------------------
# STEP 5: Create Visual Chart & Convert to Base64 Image for HTML Embedding
# ------------------------------------------------------------------------------
# [What the code does]: Draws a Seaborn bar chart and saves it into memory as a
#   Base64 string so the final HTML file is 100% self-contained (no external PNGs).

plt.figure(figsize=(9, 4.5))
sns.barplot(data=cat_summary, x='net_revenue', y='category_name', palette='Blues_r')
plt.title("Net Revenue by Product Category ($)", fontsize=13, fontweight='bold')
plt.xlabel("Net Revenue ($)")
plt.ylabel("")
plt.tight_layout()

buffer = BytesIO()
plt.savefig(buffer, format='png', dpi=120)
buffer.seek(0)
chart_base64 = base64.b64encode(buffer.read()).decode('utf-8')
plt.close()


# ------------------------------------------------------------------------------
# STEP 6: Generate the Final Standalone HTML Report ('northwind_report.html')
# ------------------------------------------------------------------------------
html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Northwind Executive Sales Report</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f4f6f9; color: #222; margin: 0; padding: 30px; }}
        .container {{ max-width: 1000px; margin: auto; background: #fff; padding: 30px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }}
        h1 {{ color: #1b365d; border-bottom: 3px solid #e15f41; padding-bottom: 10px; }}
        h2 {{ color: #1b365d; margin-top: 30px; }}
        .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin: 25px 0; }}
        .kpi-card {{ background: #f8fafc; border-left: 5px solid #1b365d; padding: 15px; border-radius: 6px; }}
        .kpi-title {{ font-size: 13px; color: #64748b; text-transform: uppercase; }}
        .kpi-value {{ font-size: 24px; font-weight: bold; color: #0f172a; margin-top: 5px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #e2e8f0; }}
        th {{ background-color: #1b365d; color: white; }}
        tr:hover {{ background-color: #f1f5f9; }}
        .chart-box {{ text-align: center; margin: 25px 0; }}
        .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 25px; }}
    </style>
</head>
<body>
<div class="container">
    <h1>Northwind Executive Sales Report</h1>
    <p>Live analytical summary generated directly from PostgreSQL (<code>northwind_psql</code>).</p>

    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-title">Total Net Revenue</div>
            <div class="kpi-value">${total_revenue:,.2f}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">Total Orders</div>
            <div class="kpi-value">{total_orders:,}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">Avg Order Value</div>
            <div class="kpi-value">${avg_order_value:,.2f}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">Units Sold</div>
            <div class="kpi-value">{total_items_sold:,}</div>
        </div>
    </div>

    <h2>1. Revenue Breakdown by Product Category</h2>
    <div class="chart-box">
        <img src="data:image/png;base64,{chart_base64}" alt="Category Revenue Chart" style="max-width:100%;">
    </div>
    {cat_summary.to_html(index=False, float_format=lambda x: f"{x:,.2f}")}

    <div class="two-col">
        <div>
            <h2>2. Top 5 Countries</h2>
            {country_summary.to_html(index=False, float_format=lambda x: f"{x:,.2f}")}
        </div>
        <div>
            <h2>3. Top 3 Employees</h2>
            {emp_summary.to_html(index=False, float_format=lambda x: f"{x:,.2f}")}
        </div>
    </div>
</div>
</body>
</html>
"""

report_filename = "northwind_report.html"
with open(report_filename, "w", encoding="utf-8") as f:
    f.write(html_content)

conn.close()   # close the database connection once everything is done

print("\n" + "=" * 70)
print(f"SUCCESS! Open '{report_filename}' in your browser to view the live dashboard.")
print("=" * 70)
