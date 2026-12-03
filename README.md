# OpsFlow - Python-Based Operations & Data Processing Platform

## Overview
OpsFlow is a backend application that manages customers, products, and orders, processes bulk CSV datasets, validates records, detects duplicates, and generates operational reports. It demonstrates Python best practices including OOP design, RESTful API development, DSA implementations, and automated testing.

## Technology Stack
- Python 3.12
- FastAPI
- SQLAlchemy 2.x (SQLite / PostgreSQL)
- Pydantic 2.x
- Pytest
- Git & GitHub
- GitHub Actions

## Project Structure
```
opsflow/
├── app/
│   ├── api/           # REST API routes (customers, products, orders, reports)
│   ├── models/        # SQLAlchemy models (Customer, Product, Order, OrderItem)
│   ├── schemas/       # Pydantic schemas for request/response validation
│   ├── services/      # Business logic layer (customer_service, product_service)
│   ├── repositories/  # Data access pattern (customer_repository, product_repository)
│   ├── core/          # Configuration, database setup, dependencies
│   └── main.py        # FastAPI application entry point
│
├── processing/
│   ├── csv_reader.py  # CSV file reading and parsing
│   ├── validator.py   # Data validation layer (Pydantic + custom business validation)
│   ├── duplicate_detector.py  # DSA: Duplicate detection with hash maps, Bloom filter, fuzzy matching
│   └── transformer.py # DSA: Transformer pipeline with Cleaners (trim, normalize, parse)
│
├── scripts/
│   └── run_pipeline.py  # End-to-end CSV pipeline execution script
│
├── tests/
│   ├── unit/          # Unit tests for DSA, validator, transformer (31 tests)
│   └── integration/   # API integration tests using FastAPI TestClient
│
├── data/
│   └── sample.csv     # Sample CSV data for pipeline processing
│
├── docs/
│   ├── requirements.md
│   ├── architecture.md
│   └── api_documentation.md
│
├── .github/workflows/
│   └── ci.yml         # GitHub Actions CI/CD workflow
│
├── requirements.txt   # Project dependencies
└── .gitignore
```

## Development Roadmap
1. ✅ Project setup and requirements
2. ✅ Python OOP implementation (Customer, Product, Order models with encapsulation, properties, relationships)
3. ✅ Database development (SQLite/PostgreSQL via SQLAlchemy 2.x, CRUD operations, relationships)
4. ✅ REST API development (FastAPI endpoints with pagination, filtering, sorting, validation)
5. ✅ Data processing engine (CSV pipeline, transformer with Cleaners, duplicate detection)
6. ✅ Reporting and automation (Report API endpoints: sales summary, customer growth, product analytics, inventory alerts)
7. ✅ Testing and debugging (31 unit tests + integration API tests, all passing)
8. ✅ GitHub and CI/CD (GitHub Actions workflow configured)

## Prerequisites
- Python 3.12
- pip (Python package manager)
- Git

## Quick Start
```bash
# 1. Clone and set up
git clone <repository-url>
cd opsflow
python -m venv venv
.\venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
uvicorn app.main:app --reload

# 4. Access API at http://localhost:8000
# 5. Access docs at http://localhost:8000/api/docs
```

## API Endpoints
### Customers
- `GET /` - Root endpoint
- `GET /health` - Health check
- `POST /v1/customers/` - Create customer
- `GET /v1/customers/` - List customers (with pagination & filtering)
- `GET /v1/customers/{id}` - Get customer by ID
- `PUT /v1/customers/{id}` - Update customer
- `DELETE /v1/customers/{id}` - Delete customer

### Products
- (Endpoints available via API docs)

### Orders
- (Endpoints available via API docs)

### Reports
- `GET /v1/reports/sales/summary` - Sales summary report
- `GET /v1/reports/customers/growth` - Customer growth report
- `GET /v1/reports/products/analytics` - Product analytics
- `GET /v1/reports/inventory/alerts` - Low stock alerts
- `GET /v1/reports/orders/timeline` - Order timeline

## CSV Pipeline Processing
The data processing engine handles CSV import with the following steps:
1. **CSV Reading**: Read rows from sample.csv
2. **Customer Parsing**: Parse customer records, reject invalid/empty names
3. **Product Parsing**: Parse product records with price/stock validation
4. **Duplicate Detection**: Detect exact email duplicates and fuzzy name matches
5. **Data Transformation**: Apply Cleaners pipeline (trim_strings, empty_to_none, normalize_name_case, normalize_phone, parse_bool_fields, parse_float_fields, parse_int_fields)

Sample output:
- CSV reading: 5 rows processed
- Customer parsing: Empty-name records rejected
- Product parsing: Invalid price/stock records rejected
- Duplicate detection: 1 email duplicate + 1 name fuzzy duplicate found
- Data transformer: String trimming, empty-to-None conversion, bool/int/float parsing successful

## Testing
All tests can be run with:
```bash
python -m pytest tests/ -x --no-cov
```

Unit tests cover:
- Duplicate detection DSA (8 tests): normalize_text, normalize_email, detect_duplicates_exact, detect_duplicates_by_email, detect_duplicates_fuzzy_name, BloomFilter, DuplicateMatch, group_duplicate_clusters
- Validator (10 tests): customer/product/order data validation, ValidationResult errors/warnings, to_dict method
- Transformer (13 tests): add_step, transform, Cleaners methods (trim_strings, empty_to_none, normalize_name_case, normalize_phone, parse_bool_fields, parse_float_fields, parse_int_fields), pipeline tests for customer/product/order

Integration tests cover all Customer API endpoints: root, health, create (with duplicate email test), list, get, update, delete (verify 404 after delete).

## CI/CD
GitHub Actions workflow (.github/workflows/ci.yml) runs:
- Python test suite on every push/PR
- Dependency installation
- Application build verification
- Deployment on main branch push