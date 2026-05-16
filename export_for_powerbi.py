import psycopg2
import pandas as pd
import os
# EXPORT SCRIPT: PostgreSQL → CSV for Power BI Import
# This script runs all SQL queries and exports results as CSV
# files that can be imported into Power BI on any machine.

DB_CONN = "postgresql://rishavraj@localhost:5432/ecommerce_db"
OUTPUT_DIR = "powerbi_data"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine
engine = create_engine(DB_CONN)

print("Exporting data for Power BI...")

# 1. Monthly Revenue (MoM Growth)
print("  [1/4] Exporting monthly revenue trends...")
q_monthly = """
WITH monthly_agg AS (
    SELECT 
        DATE_TRUNC('month', order_date)::DATE as order_month,
        COUNT(DISTINCT order_id) as total_orders,
        SUM(quantity) as total_items_sold,
        ROUND(SUM(total_amount)::numeric, 2) as monthly_revenue
    FROM fact_sales
    WHERE status = 'Completed'
    GROUP BY 1
)
SELECT 
    order_month,
    total_orders,
    total_items_sold,
    monthly_revenue,
    ROUND(LAG(monthly_revenue) OVER (ORDER BY order_month)::numeric, 2) as previous_month_revenue,
    ROUND(((monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY order_month)) / 
        NULLIF(LAG(monthly_revenue) OVER (ORDER BY order_month), 0) * 100)::numeric, 2) as mom_growth_pct
FROM monthly_agg
ORDER BY order_month;
"""
df = pd.read_sql(q_monthly, engine)
df.to_csv(f"{OUTPUT_DIR}/monthly_revenue.csv", index=False)
print(f"     → Saved {len(df)} rows to {OUTPUT_DIR}/monthly_revenue.csv")

# 2. Product Category Performance
print("  [2/4] Exporting product category performance...")
q_category = """
WITH CategoryRevenue AS (
    SELECT 
        p.category,
        ROUND(SUM(f.total_amount)::numeric, 2) as total_revenue,
        COUNT(DISTINCT f.order_id) as total_orders,
        SUM(f.quantity) as total_items_sold
    FROM fact_sales f
    JOIN dim_products p ON f.product_id = p.product_id
    WHERE f.status = 'Completed'
    GROUP BY 1
),
TotalRev AS (SELECT SUM(total_revenue) as grand_total FROM CategoryRevenue)
SELECT 
    c.category,
    c.total_revenue,
    c.total_orders,
    c.total_items_sold,
    ROUND((c.total_revenue / t.grand_total * 100)::numeric, 2) as pct_of_total_revenue
FROM CategoryRevenue c CROSS JOIN TotalRev t
ORDER BY c.total_revenue DESC;
"""
df = pd.read_sql(q_category, engine)
df.to_csv(f"{OUTPUT_DIR}/category_performance.csv", index=False)
print(f"     → Saved {len(df)} rows to {OUTPUT_DIR}/category_performance.csv")

# 3. RFM Customer Segments (Main export for Power BI)
print("  [3/4] Exporting RFM customer segments...")
q_rfm = """
WITH RFM_Base AS (
    SELECT 
        customer_id,
        MAX(order_date) as last_purchase_date,
        ROUND(EXTRACT(EPOCH FROM ((SELECT MAX(order_date) FROM fact_sales) - MAX(order_date)))/86400) as Recency,
        COUNT(DISTINCT order_id) as Frequency,
        ROUND(SUM(total_amount)::numeric, 2) as MonetaryValue
    FROM fact_sales
    WHERE status = 'Completed'
    GROUP BY 1
),
RFM_Scores AS (
    SELECT 
        customer_id,
        last_purchase_date,
        Recency,
        Frequency,
        MonetaryValue,
        NTILE(4) OVER (ORDER BY Recency DESC) as R_Score,
        NTILE(4) OVER (ORDER BY Frequency ASC) as F_Score,
        NTILE(4) OVER (ORDER BY MonetaryValue ASC) as M_Score
    FROM RFM_Base
)
SELECT 
    customer_id,
    last_purchase_date,
    Recency as days_since_last_purchase,
    Frequency as total_orders,
    MonetaryValue as total_spent,
    R_Score,
    F_Score,
    M_Score,
    CONCAT(R_Score::TEXT, F_Score::TEXT, M_Score::TEXT) as RFM_Cell,
    CASE 
        WHEN R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4 THEN 'Champions'
        WHEN R_Score >= 3 AND F_Score >= 3 THEN 'Loyal Customers'
        WHEN R_Score >= 3 AND F_Score BETWEEN 1 AND 2 THEN 'Recent Customers'
        WHEN R_Score BETWEEN 2 AND 3 AND F_Score >= 3 THEN 'Potential Loyalists'
        WHEN R_Score <= 2 AND F_Score >= 3 THEN 'At Risk'
        WHEN R_Score <= 2 AND F_Score <= 2 THEN 'Hibernating / Churned'
        ELSE 'Others'
    END as Customer_Segment
FROM RFM_Scores
ORDER BY MonetaryValue DESC;
"""
df = pd.read_sql(q_rfm, engine)
df.to_csv(f"{OUTPUT_DIR}/rfm_segments.csv", index=False)
# Print segment summary
summary = df['customer_segment'].value_counts()
print(f"     → Saved {len(df)} customers to {OUTPUT_DIR}/rfm_segments.csv")
print("     Segment Breakdown:")
for seg, count in summary.items():
    print(f"       {seg:<30} {count:>5} customers")

# 4. Payment Method Breakdown
print("  [4/4] Exporting payment method breakdown...")
q_payment = """
SELECT 
    payment_method,
    COUNT(*) as total_orders,
    ROUND(SUM(total_amount)::numeric, 2) as total_revenue,
    ROUND((COUNT(*) * 100.0 / SUM(COUNT(*)) OVER ())::numeric, 2) as pct_orders
FROM fact_sales
WHERE status = 'Completed'
GROUP BY 1
ORDER BY total_orders DESC;
"""
df = pd.read_sql(q_payment, engine)
df.to_csv(f"{OUTPUT_DIR}/payment_methods.csv", index=False)
print(f"     → Saved {len(df)} rows to {OUTPUT_DIR}/payment_methods.csv")

# 5. Customer LTV (Lifetime Value) — KEY RESUME METRIC
# LTV Formula: Avg Order Value × Purchase Frequency × Customer Lifespan (years)
# This justifies "customer LTV" KPI mentioned in your resume
print("  [5/5] Calculating Customer LTV...")
q_ltv = """
WITH customer_stats AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id)                                        AS total_orders,
        ROUND(SUM(total_amount)::numeric, 2)                            AS total_spent,
        ROUND(AVG(total_amount)::numeric, 2)                            AS avg_order_value,
        MIN(order_date)::DATE                                           AS first_purchase,
        MAX(order_date)::DATE                                           AS last_purchase,
        -- Customer lifespan in years (min 1 month = 0.083 yr to avoid divide by zero)
        GREATEST(
            EXTRACT(EPOCH FROM (MAX(order_date) - MIN(order_date))) / 86400.0 / 365.0,
            0.083
        )                                                               AS lifespan_years
    FROM fact_sales
    WHERE status = 'Completed'
    GROUP BY customer_id
),
ltv_calc AS (
    SELECT
        customer_id,
        total_orders,
        total_spent,
        avg_order_value,
        first_purchase,
        last_purchase,
        ROUND(lifespan_years::numeric, 2)                              AS lifespan_years,
        -- Purchase frequency = orders per year
        ROUND((total_orders / lifespan_years)::numeric, 2)            AS purchase_freq_per_year,
        -- LTV = Avg Order Value × Annual Purchase Frequency × Lifespan
        ROUND((avg_order_value * (total_orders / lifespan_years) * lifespan_years)::numeric, 2) AS ltv,
        -- Simplified LTV = total spent (since we have full history)
        ROUND(total_spent::numeric, 2)                                 AS historical_ltv
    FROM customer_stats
)
SELECT
    customer_id,
    total_orders,
    total_spent,
    avg_order_value,
    purchase_freq_per_year,
    lifespan_years,
    ltv                 AS predicted_ltv,
    historical_ltv,
    CASE
        WHEN historical_ltv >= 24500 THEN 'High Value'
        WHEN historical_ltv >= 17700 THEN 'Mid Value'
        ELSE 'Low Value'
    END                 AS ltv_segment
FROM ltv_calc
ORDER BY historical_ltv DESC;
"""
df_ltv = pd.read_sql(q_ltv, engine)
df_ltv.to_csv(f"{OUTPUT_DIR}/customer_ltv.csv", index=False)

# Print LTV summary
ltv_summary = df_ltv['ltv_segment'].value_counts()
avg_ltv = df_ltv['historical_ltv'].mean()
print(f"     → Saved {len(df_ltv)} customers to {OUTPUT_DIR}/customer_ltv.csv")
print(f"     Average Customer LTV : ₹{avg_ltv:,.2f}")
print("     LTV Tier Breakdown:")
for tier, count in ltv_summary.items():
    print(f"       {tier:<20} {count:>5} customers")

print()
print("=" * 55)
print("✅ ALL EXPORTS COMPLETE!")
print(f"   Files saved to: ./{OUTPUT_DIR}/")
print()
print("   HOW TO USE IN POWER BI:")
print("   1. Open Power BI Desktop (Windows) or powerbi.com")
print("   2. Get Data → Text/CSV")
print("   3. Import each file:")
print("      → monthly_revenue.csv     (Line chart  - MoM revenue trend)")
print("      → category_performance.csv (Bar chart  - Category split)")
print("      → rfm_segments.csv        (Donut chart - Customer segments)")
print("      → payment_methods.csv     (Donut chart - Payment split)")
print("      → customer_ltv.csv        (Table/Bar   - Customer LTV KPI)")
print("   4. Key KPI Cards to build:")
print("      → Total Revenue  (SUM of monthly_revenue)")
print("      → Avg Customer LTV (AVG of historical_ltv)")
print("      → % Champions     (rfm_segments filter)")
print("      → MoM Growth %   (last row of mom_growth_pct)")
print("=" * 55)

