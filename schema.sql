-- E-Commerce Sales Analytics Database Schema

-- 1. Create Customers Dimension Table
CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    -- Add other customer attributes if needed in the future
    registration_date DATE DEFAULT CURRENT_DATE
);

-- 2. Create Products Dimension Table
CREATE TABLE IF NOT EXISTS dim_products (
    product_id VARCHAR(20) PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    current_price DECIMAL(10, 2)
);

-- 3. Create Fact Sales Table
-- This is where the 500K records will be stored after normalization
CREATE TABLE IF NOT EXISTS fact_sales (
    order_id VARCHAR(20) PRIMARY KEY,
    customer_id VARCHAR(20) REFERENCES dim_customers(customer_id),
    product_id VARCHAR(20) REFERENCES dim_products(product_id),
    order_date TIMESTAMP NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    discount_applied DECIMAL(5, 2) DEFAULT 0,
    payment_method VARCHAR(30),
    status VARCHAR(20),
    total_amount DECIMAL(10, 2) GENERATED ALWAYS AS (quantity * unit_price * (1 - discount_applied)) STORED
);

-- Indexes for performance (crucial when dealing with 500k+ rows)
CREATE INDEX idx_fact_sales_customer ON fact_sales(customer_id);
CREATE INDEX idx_fact_sales_date ON fact_sales(order_date);
CREATE INDEX idx_fact_sales_product ON fact_sales(product_id);

-- Optional: Create a materialized view or aggregate table for the PowerBI Dashboard to query fast
CREATE MATERIALIZED VIEW mv_daily_sales AS
SELECT 
    DATE(order_date) as sales_date,
    product_id,
    SUM(quantity) as total_items_sold,
    SUM(total_amount) as daily_revenue
FROM fact_sales
WHERE status = 'Completed'
GROUP BY 1, 2;
