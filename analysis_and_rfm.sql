-- ADVANCED SQL ANALYSIS & RFM SEGMENTATION

-- 1. Seasonal Demand Patterns (Month-over-Month Revenue)
-- Identifies peak seasons and revenue trends.
SELECT 
    DATE_TRUNC('month', order_date) as order_month,
    COUNT(DISTINCT order_id) as total_orders,
    SUM(quantity) as total_items_sold,
    SUM(total_amount) as monthly_revenue,
    LAG(SUM(total_amount)) OVER (ORDER BY DATE_TRUNC('month', order_date)) as previous_month_revenue,
    (SUM(total_amount) - LAG(SUM(total_amount)) OVER (ORDER BY DATE_TRUNC('month', order_date))) / 
        LAG(SUM(total_amount)) OVER (ORDER BY DATE_TRUNC('month', order_date)) * 100 as mom_growth_percentage
FROM fact_sales
WHERE status = 'Completed'
GROUP BY 1
ORDER BY 1;

-- 2. Churn Trends (Cohort Analysis - Time between orders)
-- Identifies average days between purchases to predict churn thresholds.
WITH CustomerPurchases AS (
    SELECT 
        customer_id,
        order_date,
        LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date) as previous_order_date
    FROM fact_sales
    WHERE status = 'Completed'
),
PurchaseGaps AS (
    SELECT 
        customer_id,
        EXTRACT(EPOCH FROM (order_date - previous_order_date))/86400 as days_between_orders
    FROM CustomerPurchases
    WHERE previous_order_date IS NOT NULL
)
SELECT 
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_between_orders) as median_days_to_repurchase,
    AVG(days_between_orders) as avg_days_to_repurchase,
    MAX(days_between_orders) as max_days_to_repurchase
FROM PurchaseGaps;

-- 3. Revenue Segments & Product Performance
-- Identifies top performing product categories and their revenue contribution.
WITH CategoryRevenue AS (
    SELECT 
        p.category,
        SUM(f.total_amount) as total_revenue,
        COUNT(DISTINCT f.order_id) as total_orders
    FROM fact_sales f
    JOIN dim_products p ON f.product_id = p.product_id
    WHERE f.status = 'Completed'
    GROUP BY 1
),
TotalRev AS (
    SELECT SUM(total_revenue) as grand_total FROM CategoryRevenue
)
SELECT 
    c.category,
    c.total_revenue,
    c.total_orders,
    (c.total_revenue / t.grand_total) * 100 as percentage_of_total_revenue
FROM CategoryRevenue c CROSS JOIN TotalRev t
ORDER BY c.total_revenue DESC;

-- 4. RFM SEGMENTATION (Recency, Frequency, Monetary)
-- Classifies 10K+ customers into actionable tiers for targeted marketing.

-- Step A: Calculate R, F, M metrics for each customer
WITH RFM_Base AS (
    SELECT 
        customer_id,
        MAX(order_date) as last_purchase_date,
        -- Assuming 'current date' for analysis is the max date in the dataset
        EXTRACT(EPOCH FROM ((SELECT MAX(order_date) FROM fact_sales) - MAX(order_date)))/86400 as Recency,
        COUNT(DISTINCT order_id) as Frequency,
        SUM(total_amount) as MonetaryValue
    FROM fact_sales
    WHERE status = 'Completed'
    GROUP BY 1
),
-- Step B: Assign NTILE scores (1 to 4) for R, F, M
RFM_Scores AS (
    SELECT 
        customer_id,
        Recency,
        Frequency,
        MonetaryValue,
        -- For Recency, lower is better (recently purchased = higher score)
        NTILE(4) OVER (ORDER BY Recency DESC) as R_Score,
        -- For Frequency and Monetary, higher is better
        NTILE(4) OVER (ORDER BY Frequency ASC) as F_Score,
        NTILE(4) OVER (ORDER BY MonetaryValue ASC) as M_Score
    FROM RFM_Base
)
-- Step C: Segment Customers based on combined scores
SELECT 
    customer_id,
    Recency,
    Frequency,
    MonetaryValue,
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
