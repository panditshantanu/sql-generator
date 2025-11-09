#!/usr/bin/env python3
"""
AdventureWorks to MDL Converter
Converts AdventureWorks CSV files to MDL format for testing
"""
import os
import json
import pandas as pd
from pathlib import Path
import re

def analyze_csv_schema(csv_path):
    """Analyze a CSV file to determine column types and create MDL field definitions"""
    try:
        # Read first few rows to understand structure - use tab delimiter and UTF-8
        df = pd.read_csv(csv_path, nrows=10, sep='\t', encoding='utf-8', engine='python')

        fields = []
        for col in df.columns:
            # Determine field type based on pandas dtype
            dtype = df[col].dtype

            if dtype == 'int64':
                field_type = 'integer'
            elif dtype == 'float64':
                field_type = 'decimal'
            elif dtype == 'bool':
                field_type = 'boolean'
            else:
                # Check if it looks like a date
                sample_values = df[col].dropna().head(3).astype(str)
                if any(re.match(r'\d{4}-\d{2}-\d{2}', str(val)) for val in sample_values):
                    field_type = 'date'
                else:
                    field_type = 'string'

            fields.append({
                'name': col,
                'type': field_type,
                'description': f'{col} field'
            })

        return fields

    except Exception as e:
        print(f"Error analyzing {csv_path}: {e}")
        return []

def create_adventureworks_mdl():
    """Create MDL definition from AdventureWorks CSV files"""

    adventureworks_path = Path("data/adventureworks/sql-server-samples/samples/databases/adventure-works/oltp-install-script")
    mdl_definition = {
        "name": "AdventureWorks",
        "description": "Microsoft AdventureWorks sample database - comprehensive business database with sales, purchasing, and HR data",
        "version": "1.0",
        "models": [],
        "metrics": [],
        "relationships": [],
        "dimensions": [],
        "business_terms": []
    }

    # Key tables to include (most important financial/business tables)
    key_tables = {
        'SalesOrderHeader': {
            'description': 'Sales order header information including customer, dates, and totals',
            'category': 'sales'
        },
        'SalesOrderDetail': {
            'description': 'Sales order line items with product, quantity, and pricing details',
            'category': 'sales'
        },
        'Customer': {
            'description': 'Customer information and demographics',
            'category': 'customer'
        },
        'Product': {
            'description': 'Product catalog with pricing and inventory information',
            'category': 'product'
        },
        'Employee': {
            'description': 'Employee information including job titles and departments',
            'category': 'hr'
        },
        'PurchaseOrderHeader': {
            'description': 'Purchase order headers for vendor orders',
            'category': 'purchasing'
        },
        'Vendor': {
            'description': 'Vendor/supplier information',
            'category': 'purchasing'
        },
        'TransactionHistory': {
            'description': 'Product transaction history',
            'category': 'inventory'
        }
    }

    print("Analyzing AdventureWorks CSV files...")

    for csv_file in adventureworks_path.glob("*.csv"):
        table_name = csv_file.stem

        if table_name in key_tables:
            print(f"Processing {table_name}...")

            fields = analyze_csv_schema(csv_file)
            if fields:
                model = {
                    'name': table_name,
                    'description': key_tables[table_name]['description'],
                    'ref_sql': f'SELECT * FROM {table_name}',
                    'properties': fields,
                    'metrics': [],
                    'relationships': [],
                    'dimensions': []
                }

                mdl_definition['models'].append(model)

    # Add some sample metrics
    mdl_definition['metrics'] = [
        {
            'name': 'total_sales',
            'description': 'Total sales amount across all orders',
            'model_name': 'SalesOrderHeader',
            'expression': 'SUM(TotalDue)',
            'metric_type': 'sum',
            'unit': 'currency'
        },
        {
            'name': 'active_customers',
            'description': 'Count of customers with orders',
            'model_name': 'Customer',
            'expression': 'COUNT(DISTINCT CustomerID)',
            'metric_type': 'countDistinct',
            'filters': [{'field': 'SalesOrderHeader.CustomerID', 'operator': 'is not null'}]
        },
        {
            'name': 'average_order_value',
            'description': 'Average value of sales orders',
            'model_name': 'SalesOrderHeader',
            'expression': 'AVG(TotalDue)',
            'metric_type': 'avg',
            'unit': 'currency'
        }
    ]

    # Add business terms
    mdl_definition['business_terms'] = [
        {
            'term': 'revenue',
            'synonyms': ['sales', 'income', 'turnover'],
            'description': 'Total revenue from sales transactions'
        },
        {
            'term': 'customer',
            'synonyms': ['client', 'buyer', 'purchaser'],
            'description': 'Individual or organization that purchases products'
        },
        {
            'term': 'inventory',
            'synonyms': ['stock', 'product_inventory'],
            'description': 'Products available for sale'
        }
    ]

    return mdl_definition

def main():
    """Main function to create AdventureWorks MDL"""
    print("Creating AdventureWorks MDL definition...")

    mdl_definition = create_adventureworks_mdl()

    # Save to file
    output_path = Path("data/adventureworks_mdl.json")
    with open(output_path, 'w') as f:
        json.dump(mdl_definition, f, indent=2)

    print(f"✓ AdventureWorks MDL saved to {output_path}")
    print(f"✓ Created {len(mdl_definition['models'])} models")
    print(f"✓ Created {len(mdl_definition['metrics'])} metrics")
    print(f"✓ Created {len(mdl_definition['business_terms'])} business terms")

if __name__ == "__main__":
    main()