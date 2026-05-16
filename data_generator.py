import pandas as pd
# pyrefly: ignore [missing-import]
import numpy as np
import random
from datetime import datetime, timedelta

def generate_ecommerce_data(num_records=500000, output_file='raw_ecommerce_data.csv'):
    print(f"Generating {num_records} records...")
    
    np.random.seed(42)
    
    # Generate Customer IDs (10,000 unique customers as per resume)
    customer_ids = [f'CUST_{str(i).zfill(5)}' for i in range(1, 10001)]
    
    # Generate Product IDs (100 products)
    categories = ['Electronics', 'Clothing', 'Home & Kitchen', 'Beauty', 'Sports']
    products = []
    for i in range(1, 101):
        category = random.choice(categories)
        base_price = round(random.uniform(10.0, 500.0), 2)
        products.append({
            'product_id': f'PROD_{str(i).zfill(3)}',
            'category': category,
            'price': base_price
        })
    
    # Generate Dates (Over the last 2 years)
    start_date = datetime(2022, 1, 1)
    end_date = datetime(2023, 12, 31)
    date_range = (end_date - start_date).days
    
    # Pre-allocate data lists for performance
    data_customer_id = np.random.choice(customer_ids, num_records)
    
    # Simulate seasonal demand (more orders in Nov/Dec)
    dates = []
    for _ in range(num_records):
        random_day = random.randint(0, date_range)
        date_obj = start_date + timedelta(days=random_day)
        # Increase probability of Q4 orders for seasonality
        if date_obj.month in [11, 12] and random.random() < 0.3:
            random_day = random.randint(date_range - 60, date_range)
            date_obj = start_date + timedelta(days=random_day)
        dates.append(date_obj)
        
    product_choices = [random.choice(products) for _ in range(num_records)]
    
    df = pd.DataFrame({
        'order_id': [f'ORD_{i}' for i in range(1000000, 1000000 + num_records)],
        'customer_id': data_customer_id,
        'order_date': dates,
        'product_id': [p['product_id'] for p in product_choices],
        'product_category': [p['category'] for p in product_choices],
        'quantity': np.random.randint(1, 6, num_records), # 1 to 5 items
        'unit_price': [p['price'] for p in product_choices],
        'discount_applied': np.random.choice([0, 0.05, 0.10, 0.20], num_records, p=[0.7, 0.1, 0.1, 0.1]),
        'payment_method': np.random.choice(['Credit Card', 'PayPal', 'Debit Card', 'UPI'], num_records),
        'status': np.random.choice(['Completed', 'Completed', 'Completed', 'Refunded', 'Cancelled'], num_records)
    })
    
    # Add some messy data for the ETL process to clean
    # 1. Nulls in payment method
    messy_indices = np.random.choice(df.index, size=int(num_records * 0.02), replace=False)
    df.loc[messy_indices, 'payment_method'] = np.nan
    
    # 2. Negative quantities (errors)
    error_indices = np.random.choice(df.index, size=int(num_records * 0.005), replace=False)
    df.loc[error_indices, 'quantity'] = -1
    
    print("Writing to CSV...")
    df.to_csv(output_file, index=False)
    print(f"Dataset generated successfully at {output_file}")

if __name__ == "__main__":
    # Generate 500,000 records
    generate_ecommerce_data(500000)
