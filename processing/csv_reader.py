"""CSV Reader module for OpsFlow.

Handles reading and parsing CSV files for customers, products, and orders.
"""

import csv
import io
from typing import List, Optional, Type, TypeVar, Any
from datetime import datetime

from app.models.customer import Customer
from app.models.product import Product
from app.models.order import Order, OrderItem
from app.schemas.customer import CustomerCreate
from app.schemas.product import ProductCreate
from app.schemas.order import OrderCreate, OrderItemCreate

T = TypeVar('T')

class CsvRowResult:
    """Result of parsing a CSV row, indicating success or failure."""

    def __init__(self, success: bool, data: Optional[dict] = None,
                 error: Optional[str] = None, row_index: Optional[int] = None):
        self.success = success
        self.data = data
        self.error = error
        self.row_index = row_index

    def __repr__(self) -> str:
        if self.success:
            return f"CsvRowResult(success=True, row_index={self.row_index})"
        return f"CsvRowResult(success=False, error='{self.error}', row_index={self.row_index})"


class CsvReader:
    """Reader for CSV files with validation and type conversion."""

    @staticmethod
    def read_file(file_path: str) -> List[dict]:
        """Read a CSV file and return list of dictionaries.

        Args:
            file_path: Path to the CSV file

        Returns:
            List of dictionaries representing each row
        """
        rows = []
        with open(file_path, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for index, row in enumerate(reader):
                rows.append({
                    'index': index,
                    'data': dict(row),
                })
        return rows

    @staticmethod
    def parse_customer_row(row_data: dict, row_index: int) -> CsvRowResult:
        """Parse a CSV row into a customer data dictionary."""
        try:
            name = row_data.get('name', '').strip()
            email = row_data.get('email', '').strip()

            if not name:
                return CsvRowResult(False, error="Missing required field: name", row_index=row_index)
            if not email:
                return CsvRowResult(False, error="Missing required field: email", row_index=row_index)
            if '@' not in email:
                return CsvRowResult(False, error=f"Invalid email format at row {row_index}", row_index=row_index)

            data = {
                'name': name,
                'email': email,
                'phone': row_data.get('phone', '').strip() or None,
                'address': row_data.get('address', '').strip() or None,
                'city': row_data.get('city', '').strip() or None,
                'state': row_data.get('state', '').strip() or None,
                'postal_code': row_data.get('postal_code', '').strip() or None,
                'country': row_data.get('country', '').strip() or None,
            }
            return CsvRowResult(success=True, data=data, row_index=row_index)
        except Exception as e:
            return CsvRowResult(False, error=f"Error parsing customer row {row_index}: {str(e)}", row_index=row_index)

    @staticmethod
    def parse_product_row(row_data: dict, row_index: int) -> CsvRowResult:
        """Parse a CSV row into a product data dictionary."""
        try:
            name = row_data.get('name', '').strip()
            sku = row_data.get('sku', '').strip()
            if not name:
                return CsvRowResult(False, error="Missing required field: name", row_index=row_index)
            if not sku:
                return CsvRowResult(False, error="Missing required field: sku", row_index=row_index)

            price_str = row_data.get('price', '0').strip()
            try:
                price = float(price_str)
                if price < 0:
                    raise ValueError("Price must be non-negative")
            except ValueError:
                return CsvRowResult(False, error=f"Invalid price format at row {row_index}: '{price_str}'", row_index=row_index)

            stock_str = row_data.get('stock_quantity', '0').strip()
            try:
                stock_quantity = int(stock_str)
                if stock_quantity < 0:
                    raise ValueError("Stock quantity must be non-negative")
            except ValueError:
                return CsvRowResult(False, error=f"Invalid stock quantity format at row {row_index}: '{stock_str}'", row_index=row_index)

            description = row_data.get('description', '').strip() or None
            cost_price_str = row_data.get('cost_price', '0').strip()
            try:
                cost_price = float(cost_price_str) if cost_price_str else 0.0
                if cost_price < 0:
                    raise ValueError("Cost price must be non-negative")
            except ValueError:
                return CsvRowResult(False, error=f"Invalid cost price format at row {row_index}: '{cost_price_str}'", row_index=row_index)

            is_active_str = row_data.get('is_active', 'True').strip()
            is_featured_str = row_data.get('is_featured', 'False').strip()
            data = {
                'name': name,
                'sku': sku,
                'description': description,
                'price': price,
                'cost_price': cost_price,
                'stock_quantity': stock_quantity,
                'is_active': is_active_str.lower() in ('true', '1', 'yes') if is_active_str else True,
                'is_featured': is_featured_str.lower() in ('true', '1', 'yes') if is_featured_str else False,
                'category': row_data.get('category', '').strip() or None,
                'supplier': row_data.get('supplier', '').strip() or None,
                'weight': row_data.get('weight', '').strip() or None,
                'dimensions': row_data.get('dimensions', '').strip() or None,
            }
            return CsvRowResult(success=True, data=data, row_index=row_index)
        except Exception as e:
            return CsvRowResult(False, error=f"Error parsing product row {row_index}: {str(e)}", row_index=row_index)

    @staticmethod
    def parse_order_row(row_data: dict, row_index: int,
                        customers: dict, products: dict) -> CsvRowResult:
        """Parse a CSV row into an order data dictionary."""
        try:
            customer_id_str = row_data.get('customer_id', '').strip()
            items_str = row_data.get('items', '').strip()
            if not customer_id_str:
                return CsvRowResult(False, error="Missing required field: customer_id", row_index=row_index)
            try:
                customer_id = int(customer_id_str)
            except ValueError:
                return CsvRowResult(False, error=f"Invalid customer_id format at row {row_index}: '{customer_id_str}'", row_index=row_index)
            if customer_id not in customers:
                return CsvRowResult(False, error=f"Customer ID {customer_id} not found at row {row_index}", row_index=row_index)

            items = []
            if not items_str:
                return CsvRowResult(False, error=f"Order must contain at least one item at row {row_index}", row_index=row_index)
            for item_pair in items_str.split(','):
                item_pair = item_pair.strip()
                if not item_pair:
                    return CsvRowResult(False, error=f"Invalid empty item entry at row {row_index}", row_index=row_index)
                try:
                    product_id_str, quantity_str = item_pair.split(':')
                    product_id = int(product_id_str.strip())
                    quantity = int(quantity_str.strip())
                except ValueError:
                    return CsvRowResult(False, error=f"Invalid items format at row {row_index}: '{item_pair}'", row_index=row_index)
                if product_id not in products:
                    return CsvRowResult(False, error=f"Product ID {product_id} not found at row {row_index}", row_index=row_index)
                if quantity < 1:
                    return CsvRowResult(False, error=f"Quantity must be at least 1 at row {row_index}", row_index=row_index)
                items.append({'product_id': product_id, 'quantity': quantity})

            return CsvRowResult(success=True, data={'customer_id': customer_id, 'items': items}, row_index=row_index)
        except Exception as e:
            return CsvRowResult(False, error=f"Error parsing order row {row_index}: {str(e)}", row_index=row_index)


class CsvImportResult:
    """Result of CSV import operation."""

    def __init__(self):
        self.total_rows = 0
        self.successful_rows = 0
        self.failed_rows = 0
        self.errors: List[str] = []
        self.created_customers = 0
        self.created_products = 0
        self.created_orders = 0
        self.processed_rows: List[CsvRowResult] = []


class CsvImporter:
    """Importer for CSV data into the database."""

    def __init__(self, db_session):
        self.db = db_session
        self.results = CsvImportResult()

    def _start_import(self) -> None:
        """Start a fresh result summary for each import operation."""
        self.results = CsvImportResult()

    def _commit_import(self) -> None:
        """Commit the import, or report a full rollback accurately."""
        try:
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self.results.created_customers = 0
            self.results.created_products = 0
            self.results.created_orders = 0
            self.results.successful_rows = 0
            self.results.failed_rows = self.results.total_rows
            self.results.errors.append(f"Commit failed; all rows rolled back: {exc}")

    def import_customers(self, file_path: str) -> CsvImportResult:
        """Import customers from CSV file."""
        self._start_import()
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)
        for row_info in rows:
            parse_result = CsvReader.parse_customer_row(row_info['data'], row_info['index'])
            self.results.processed_rows.append(parse_result)
            if parse_result.success:
                try:
                    customer_data = CustomerCreate(**parse_result.data)
                    from sqlalchemy import select
                    existing = self.db.execute(select(Customer).where(Customer.email == customer_data.email)).scalar_one_or_none()
                    if not existing:
                        self.db.add(Customer(**customer_data.model_dump(), is_active=True))
                        self.results.created_customers += 1
                    self.results.successful_rows += 1
                except Exception as e:
                    self.results.failed_rows += 1
                    self.results.errors.append(f"Row {row_info['index']}: {str(e)}")
            else:
                self.results.failed_rows += 1
                self.results.errors.append(f"Row {row_info['index']}: {parse_result.error}")
        self._commit_import()
        return self.results

    def import_products(self, file_path: str) -> CsvImportResult:
        """Import products from CSV file."""
        self._start_import()
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)
        for row_info in rows:
            parse_result = CsvReader.parse_product_row(row_info['data'], row_info['index'])
            self.results.processed_rows.append(parse_result)
            if parse_result.success:
                try:
                    product_data = parse_result.data
                    from sqlalchemy import select
                    existing = self.db.execute(select(Product).where(Product.sku == product_data['sku'])).scalar_one_or_none()
                    if not existing:
                        self.db.add(Product(**product_data, product_metadata=None))
                        self.results.created_products += 1
                    else:
                        for field, value in product_data.items():
                            setattr(existing, field, value)
                    self.results.successful_rows += 1
                except Exception as e:
                    self.results.failed_rows += 1
                    self.results.errors.append(f"Row {row_info['index']}: {str(e)}")
            else:
                self.results.failed_rows += 1
                self.results.errors.append(f"Row {row_info['index']}: {parse_result.error}")
        self._commit_import()
        return self.results

    def import_orders(self, file_path: str,
                      existing_customers: dict = None,
                      existing_products: dict = None) -> CsvImportResult:
        """Import orders from CSV file."""
        self._start_import()
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)
        if existing_customers is None:
            from sqlalchemy import select
            existing_customers = {c.id: c for c in self.db.execute(select(Customer)).scalars().all()}
        if existing_products is None:
            from sqlalchemy import select
            existing_products = {p.id: p for p in self.db.execute(select(Product)).scalars().all()}

        for row_info in rows:
            parse_result = CsvReader.parse_order_row(row_info['data'], row_info['index'], existing_customers, existing_products)
            self.results.processed_rows.append(parse_result)
            if not parse_result.success:
                self.results.failed_rows += 1
                self.results.errors.append(f"Row {row_info['index']}: {parse_result.error}")
                continue
            try:
                order_data = OrderCreate(
                    customer_id=parse_result.data['customer_id'],
                    items=[OrderItemCreate(**item) for item in parse_result.data['items']],
                )
                # Validate all requested quantities before changing stock.
                requested_by_product = {}
                product_objects = {}
                for item in order_data.items:
                    product = existing_products[item.product_id]
                    requested_by_product[item.product_id] = requested_by_product.get(item.product_id, 0) + item.quantity
                    product_objects[item.product_id] = product
                for product_id, requested_quantity in requested_by_product.items():
                    product = product_objects[product_id]
                    if product.stock_quantity < requested_quantity:
                        raise ValueError(
                            f"Insufficient stock for product {product_id}: "
                            f"requested {requested_quantity}, available {product.stock_quantity}"
                        )

                subtotal = 0.0
                order_items = []
                for item in order_data.items:
                    product = product_objects[item.product_id]
                    unit_price = float(product.price)
                    item_total = unit_price * item.quantity
                    subtotal += item_total
                    order_items.append(OrderItem(
                        product_id=item.product_id,
                        quantity=item.quantity,
                        unit_price=unit_price,
                        total_price=item_total,
                    ))
                for product_id, requested_quantity in requested_by_product.items():
                    product_objects[product_id].stock_quantity -= requested_quantity

                tax = round(subtotal * 0.10, 2)
                total = round(subtotal + tax, 2)
                order_number = f"ORD-{datetime.utcnow().strftime('%Y%m%d')}-{__import__('uuid').uuid4().hex[:8].upper()}"
                new_order = Order(
                    order_number=order_number,
                    customer_id=order_data.customer_id,
                    status="pending",
                    subtotal=subtotal,
                    tax=tax,
                    total=total,
                    payment_status="pending",
                )
                new_order.items = order_items
                self.db.add(new_order)
                self.results.created_orders += 1
                self.results.successful_rows += 1
            except Exception as e:
                self.results.failed_rows += 1
                self.results.errors.append(f"Row {row_info['index']}: {str(e)}")
        self._commit_import()
        return self.results
