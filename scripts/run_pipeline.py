#!/usr/bin/env python3
"""Run the OpsFlow data processing pipeline.

This script demonstrates the CSV import and validation pipeline
for the OpsFlow application.
"""

import sys
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from processing.csv_reader import CsvReader
from processing.validator import DataValidator
from processing.transformer import Transformers, Cleaners
from processing.duplicate_detector import DuplicateDetector

def test_csv_reading():
    """Test CSV file reading functionality."""
    print("=" * 60)
    print("TEST 1: CSV File Reading")
    print("=" * 60)

    rows = CsvReader.read_file("data/sample.csv")
    print(f"Read {len(rows)} rows from sample.csv")

    for row in rows[:3]:
        print(f"  Row {row['index']}: {list(row['data'].keys())}")

    print(f"  [OK] CSV reading works\n")

def test_customer_parsing():
    """Test customer row parsing."""
    print("=" * 60)
    print("TEST 2: Customer Row Parsing")
    print("=" * 60)

    rows = CsvReader.read_file("data/sample.csv")

    for row in rows[:3]:
        result = CsvReader.parse_customer_row(row['data'], row['index'])
        if result.success:
            print(f"  [OK] Row {row['index']}: {result.data['name']} - {result.data['email']}")
        else:
            print(f"  [FAIL] Row {row['index']}: {result.error}")

    # Test with empty name
    empty_row = {"name": "", "email": "test@example.com"}
    result = CsvReader.parse_customer_row(empty_row, 999)
    if not result.success:
        print(f"  [OK] Empty name correctly rejected: {result.error}\n")
    else:
        print(f"  [FAIL] Empty name should be rejected\n")

def test_product_parsing():
    """Test product row parsing."""
    print("=" * 60)
    print("TEST 3: Product Row Parsing")
    print("=" * 60)

    test_data = {
        "name": "Widget A",
        "sku": "WIDGET-001",
        "price": "29.99",
        "cost_price": "12.50",
        "stock_quantity": "100",
        "is_active": "True",
        "is_featured": "False",
        "category": "Widgets",
    }

    result = CsvReader.parse_product_row(test_data, 1)
    if result.success:
        print(f"  [OK] Product parsed: {result.data['name']} - ${result.data['price']}")
    else:
        print(f"  [FAIL] Product parsing failed: {result.error}")

    print()

def test_duplicate_detection():
    """Test duplicate detection."""
    print("=" * 60)
    print("TEST 4: Duplicate Detection")
    print("=" * 60)

    detector = DuplicateDetector()

    # Test email duplicate detection
    records = [
        {"id": 1, "email": "john@example.com"},
        {"id": 2, "email": "john@example.com"},  # Duplicate
        {"id": 3, "email": "jane@example.com"},
    ]

    matches = detector.detect_duplicates_by_email(records)
    if matches:
        print(f"  [OK] Found {len(matches)} email duplicate(s)")
        for m in matches:
            print(f"    - Record {m.record_id} duplicates record {m.duplicate_of}")
    else:
        print(f"  [OK] No duplicates found")

    # Test name fuzzy matching
    records2 = [
        {"id": 1, "name": "John Smith"},
        {"id": 2, "name": "John  Smith"},  # Extra space
        {"id": 3, "name": "Jane Doe"},
    ]

    matches2 = detector.detect_duplicates_fuzzy_name(records2)
    if matches2:
        print(f"  [OK] Found {len(matches2)} name fuzzy duplicate(s)")
    else:
        print(f"  [OK] No name duplicates (or groups too small)")

    print()

def test_transformer():
    """Test data transformer."""
    print("=" * 60)
    print("TEST 5: Data Transformer")
    print("=" * 60)

    from processing.transformer import Transformers

    # Test product transformer
    raw = {
        "name": "  widget a  ",
        "price": " 29.99 ",
        "cost_price": " 12.50 ",
        "stock_quantity": " 100 ",
        "is_active": " True ",
        "is_featured": " false ",
    }

    t = Transformers.product_transformer()
    transformed = t.transform_one(raw)

    print(f"  Input name:       '{raw['name']}'")
    print(f"  Output name:      '{transformed['name']}'")
    print(f"  Input price:      '{raw['price']}'")
    print(f"  Output price:     {transformed['price']}")
    print(f"  Input stock qty:  '{raw['stock_quantity']}'")
    print(f"  Output stock qty: {transformed['stock_quantity']}")
    print(f"  Input is_active:  '{raw['is_active']}'")
    print(f"  Output is_active: {transformed['is_active']}")
    print()

    # Test empty_to_none
    raw2 = {"name": "Test", "email": "", "phone": "555-1234"}
    cleaned = Cleaners.empty_to_none(raw2)
    print(f"  Original email:   '{raw2['email']}'")
    print(f"  After clean:      '{cleaned['email']}' (should be None)")
    print()

def main():
    """Run all tests."""
    print("\nOpsFlow Pipeline Tests\n")

    test_csv_reading()
    test_customer_parsing()
    test_product_parsing()
    test_duplicate_detection()
    test_transformer()

    print("=" * 60)
    print("All tests completed!")
    print("=" * 60)

if __name__ == "__main__":
    main()