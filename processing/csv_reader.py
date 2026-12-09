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
        """Parse a CSV row into a customer data dictionary.

        Args:
            row_data: Dictionary of column name to value from CSV
            row_index: Index of the row (for error reporting)

        Returns:
            CsvRowResult with parsed data or error information
        """
        try:
            # Required fields
            name = row_data.get('name', '').strip()
            email = row_data.get('email', '').strip()

            if not name:
                return CsvRowResult(
                    success=False,
                    error="Missing required field: name",
                    row_index=row_index
                )

            if not email:
                return CsvRowResult(
                    success=False,
                    error="Missing required field: email",
                    row_index=row_index
                )

            # Validate email format
            if '@' not in email:
                return CsvRowResult(
                    success=False,
                    error=f"Invalid email format at row {row_index}",
                    row_index=row_index
                )

            # Optional fields
            phone = row_data.get('phone', '').strip() or None
            address = row_data.get('address', '').strip() or None
            city = row_data.get('city', '').strip() or None
            state = row_data.get('state', '').strip() or None
            postal_code = row_data.get('postal_code', '').strip() or None
            country = row_data.get('country', '').strip() or None

            data = {
                'name': name,
                'email': email,
                'phone': phone,
                'address': address,
                'city': city,
                'state': state,
                'postal_code': postal_code,
                'country': country,
            }

            return CsvRowResult(success=True, data=data, row_index=row_index)

        except Exception as e:
            return CsvRowResult(
                success=False,
                error=f"Error parsing customer row {row_index}: {str(e)}",
                row_index=row_index
            )

    @staticmethod
    def parse_product_row(row_data: dict, row_index: int) -> CsvRowResult:
        """Parse a CSV row into a product data dictionary.

        Args:
            row_data: Dictionary of column name to value from CSV
            row_index: Index of the row (for error reporting)

        Returns:
            CsvRowResult with parsed data or error information
        """
        try:
            # Required fields
            name = row_data.get('name', '').strip()
            sku = row_data.get('sku', '').strip()

            if not name:
                return CsvRowResult(
                    success=False,
                    error="Missing required field: name",
                    row_index=row_index
                )

            if not sku:
                return CsvRowResult(
                    success=False,
                    error="Missing required field: sku",
                    row_index=row_index
                )

            # Parse price
            price_str = row_data.get('price', '0').strip()
            try:
                price = float(price_str)
                if price < 0:
                    raise ValueError("Price must be non-negative")
            except ValueError:
                return CsvRowResult(
                    success=False,
                    error=f"Invalid price format at row {row_index}: '{price_str}'",
                    row_index=row_index
                )

            # Parse stock quantity
            stock_str = row_data.get('stock_quantity', '0').strip()
            try:
                stock_quantity = int(stock_str)
                if stock_quantity < 0:
                    raise ValueError("Stock quantity must be non-negative")
            except ValueError:
                return CsvRowResult(
                    success=False,
                    error=f"Invalid stock quantity format at row {row_index}: '{stock_str}'",
                    row_index=row_index
                )

            # Optional fields
            description = row_data.get('description', '').strip() or None
            cost_price_str = row_data.get('cost_price', '0').strip()
            try:
                cost_price = float(cost_price_str) if cost_price_str else 0.0
                if cost_price < 0:
                    raise ValueError("Cost price must be non-negative")
            except ValueError:
                return CsvRowResult(
                    success=False,
                    error=f"Invalid cost price format at row {row_index}: '{cost_price_str}'",
                    row_index=row_index
                )

            is_active_str = row_data.get('is_active', 'True').strip()
            is_active = is_active_str.lower() in ('true', '1', 'yes') if is_active_str else True

            is_featured_str = row_data.get('is_featured', 'False').strip()
            is_featured = is_featured_str.lower() in ('true', '1', 'yes') if is_featured_str else False

            category = row_data.get('category', '').strip() or None
            supplier = row_data.get('supplier', '').strip() or None
            weight = row_data.get('weight', '').strip() or None
            dimensions = row_data.get('dimensions', '').strip() or None

            data = {
                'name': name,
                'sku': sku,
                'description': description,
                'price': price,
                'cost_price': cost_price,
                'stock_quantity': stock_quantity,
                'is_active': is_active,
                'is_featured': is_featured,
                'category': category,
                'supplier': supplier,
                'weight': weight,
                'dimensions': dimensions,
            }

            return CsvRowResult(success=True, data=data, row_index=row_index)

        except Exception as e:
            return CsvRowResult(
                success=False,
                error=f"Error parsing product row {row_index}: {str(e)}",
                row_index=row_index
            )

    @staticmethod
    def parse_order_row(row_data: dict, row_index: int,
                        customers: dict, products: dict) -> CsvRowResult:
        """Parse a CSV row into an order data dictionary.

        Args:
            row_data: Dictionary of column name to value from CSV
            row_index: Index of the row (for error reporting)
            customers: Dictionary of existing customer IDs
            products: Dictionary of existing product IDs

        Returns:
            CsvRowResult with parsed data or error information
        """
        try:
            # Required fields
            customer_id_str = row_data.get('customer_id', '').strip()
            items_str = row_data.get('items', '').strip()

            if not customer_id_str:
                return CsvRowResult(
                    success=False,
                    error="Missing required field: customer_id",
                    row_index=row_index
                )

            try:
                customer_id = int(customer_id_str)
            except ValueError:
                return CsvRowResult(
                    success=False,
                    error=f"Invalid customer_id format at row {row_index}: '{customer_id_str}'",
                    row_index=row_index
                )

            if customer_id not in customers:
                return CsvRowResult(
                    success=False,
                    error=f"Customer ID {customer_id} not found at row {row_index}",
                    row_index=row_index
                )

            # Parse items (format: product_id:quantity,product_id:quantity)
            items = []
            if items_str:
                item_pairs = items_str.split(',')
                for item_pair in item_pairs:
                    item_pair = item_pair.strip()
                    if not item_pair:
                        continue
                    try:
                        product_id_str, quantity_str = item_pair.split(':')
                        product_id = int(product_id_str.strip())
                        quantity = int(quantity_str.strip())

                        if product_id not in products:
                            return CsvRowResult(
                                success=False,
                                error=f"Product ID {product_id} not found at row {row_index}",
                                row_index=row_index
                            )

                        if quantity < 1:
                            return CsvRowResult(
                                success=False,
                                error=f"Quantity must be at least 1 at row {row_index}",
                                row_index=row_index
                            )

                        items.append({
                            'product_id': product_id,
                            'quantity': quantity,
                        })
                    except ValueError:
                        return CsvRowResult(
                            success=False,
                            error=f"Invalid items format at row {row_index}: '{item_pair}'",
                            row_index=row_index
                        )

            data = {
                'customer_id': customer_id,
                'items': items,
            }

            return CsvRowResult(success=True, data=data, row_index=row_index)

        except Exception as e:
            return CsvRowResult(
                success=False,
                error=f"Error parsing order row {row_index}: {str(e)}",
                row_index=row_index
            )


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
        """Import customers from CSV file.

        Args:
            file_path: Path to the CSV file

        Returns:
            CsvImportResult with import statistics
        """
        self._start_import()
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)

        for row_info in rows:
            parse_result = CsvReader.parse_customer_row(
                row_info['data'],
                row_info['index']
            )
            self.results.processed_rows.append(parse_result)

            if parse_result.success:
                try:
                    from app.schemas.customer import CustomerCreate
                    from datetime import datetime, timezone

                    customer_data = CustomerCreate(
                        name=parse_result.data['name'],
                        email=parse_result.data['email'],
                        phone=parse_result.data.get('phone'),
                        address=parse_result.data.get('address'),
                        city=parse_result.data.get('city'),
                        state=parse_result.data.get('state'),
                        postal_code=parse_result.data.get('postal_code'),
                        country=parse_result.data.get('country'),
                    )

                    # Check if customer already exists
                    from sqlalchemy import select
                    from app.models.customer import Customer
                    stmt = select(Customer).where(Customer.email == customer_data.email)
                    existing = self.db.execute(stmt).scalar_one_or_none()

                    if not existing:
                        new_customer = Customer(
                            name=customer_data.name,
                            email=customer_data.email,
                            phone=customer_data.phone,
                            address=customer_data.address,
                            city=customer_data.city,
                            state=customer_data.state,
                            postal_code=customer_data.postal_code,
                            country=customer_data.country,
                            is_active=True,
                        )
                        self.db.add(new_customer)
                        self.results.created_customers += 1
                        self.results.successful_rows += 1
                    else:
                        # Customer already exists, still count as successful
                        self.results.successful_rows += 1

                except Exception as e:
                    self.results.failed_rows += 1
                    self.results.errors.append(
                        f"Row {row_info['index']}: {str(e)}"
                    )
            else:
                self.results.failed_rows += 1
                self.results.errors.append(
                    f"Row {row_info['index']}: {parse_result.error}"
                )

        self._commit_import()
        return self.results

    def import_products(self, file_path: str) -> CsvImportResult:
        """Import products from CSV file.

        Args:
            file_path: Path to the CSV file

        Returns:
            CsvImportResult with import statistics
        """
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)

        for row_info in rows:
            parse_result = CsvReader.parse_product_row(
                row_info['data'],
                row_info['index']
            )
            self.results.processed_rows.append(parse_result)

            if parse_result.success:
                try:
                    from app.schemas.product import ProductCreate
                    from sqlalchemy import select
                    from app.models.product import Product

                    # Check if product with same SKU already exists
                    product_data = parse_result.data
                    stmt = select(Product).where(Product.sku == product_data['sku'])
                    existing = self.db.execute(stmt).scalar_one_or_none()

                    if not existing:
                        new_product = Product(
                            name=product_data['name'],
                            description=product_data.get('description'),
                            sku=product_data['sku'],
                            price=product_data['price'],
                            cost_price=product_data.get('cost_price', 0.0),
                            stock_quantity=product_data['stock_quantity'],
                            is_active=product_data['is_active'],
                            is_featured=product_data['is_featured'],
                            category=product_data.get('category'),
                            supplier=product_data.get('supplier'),
                            weight=product_data.get('weight'),
                            dimensions=product_data.get('dimensions'),
                            product_metadata=product_data.get('metadata'),
                        )
                        self.db.add(new_product)
                        self.results.created_products += 1
                        self.results.successful_rows += 1
                    else:
                        # Product already exists with same SKU, update it
                        existing.name = product_data['name']
                        existing.description = product_data.get('description')
                        existing.price = product_data['price']
                        existing.cost_price = product_data.get('cost_price', 0.0)
                        existing.stock_quantity = product_data['stock_quantity']
                        existing.is_active = product_data['is_active']
                        existing.is_featured = product_data['is_featured']
                        existing.category = product_data.get('category')
                        existing.supplier = product_data.get('supplier')
                        existing.weight = product_data.get('weight')
                        existing.dimensions = product_data.get('dimensions')
                        self.results.successful_rows += 1

                except Exception as e:
                    self.results.failed_rows += 1
                    self.results.errors.append(
                        f"Row {row_info['index']}: {str(e)}"
                    )
            else:
                self.results.failed_rows += 1
                self.results.errors.append(
                    f"Row {row_info['index']}: {parse_result.error}"
                )

        self._commit_import()
        return self.results

    def import_orders(self, file_path: str,
                      existing_customers: dict = None,
                      existing_products: dict = None) -> CsvImportResult:
        """Import orders from CSV file.

        Args:
            file_path: Path to the CSV file
            existing_customers: Dictionary of existing customer IDs (optional)
            existing_products: Dictionary of existing product IDs (optional)

        Returns:
            CsvImportResult with import statistics
        """
        rows = CsvReader.read_file(file_path)
        self.results.total_rows = len(rows)

        # Build lookup dictionaries if not provided
        if existing_customers is None:
            from sqlalchemy import select
            from app.models.customer import Customer
            stmt = select(Customer)
            customer_results = self.db.execute(stmt).scalars().all()
            existing_customers = {c.id: c for c in customer_results}

        if existing_products is None:
            from sqlalchemy import select
            from app.models.product import Product
            stmt = select(Product)
            product_results = self.db.execute(stmt).scalars().all()
            existing_products = {p.id: p for p in product_results}

        for row_info in rows:
            parse_result = CsvReader.parse_order_row(
                row_info['data'],
                row_info['index'],
                existing_customers,
                existing_products
            )
            self.results.processed_rows.append(parse_result)

            if parse_result.success:
                try:
                    from app.schemas.order import OrderCreate, OrderItemCreate

                    order_data = OrderCreate(
                        customer_id=parse_result.data['customer_id'],
                        items=[
                            OrderItemCreate(
                                product_id=item['product_id'],
                                quantity=item['quantity'],
                            )
                            for item in parse_result.data['items']
                        ],
                        shipping_address=parse_result.data.get('shipping_address'),
                        shipping_city=parse_result.data.get('shipping_city'),
                        shipping_state=parse_result.data.get('shipping_state'),
                        shipping_postal_code=parse_result.data.get('shipping_postal_code'),
                        shipping_country=parse_result.data.get('shipping_country'),
                        notes=parse_result.data.get('notes'),
                    )

                    # Create the order
                    from app.core.database import get_db
                    # We already have db session, use it directly

                    from sqlalchemy import select
                    from app.models.order import Order

                    # Check if order number already exists (generate unique one)
                    import uuid
                    from datetime import datetime

                    order_number = f"ORD-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

                    # Calculate totals
                    subtotal = 0.0
                    order_items = []

                    for item_data in order_data.items:
                        from sqlalchemy import select
                        from app.models.product import Product

                        product_stmt = select(Product).where(Product.id == item_data['product_id'])
                        product_result = self.db.execute(product_stmt).scalar_one_or_none()

                        if not product_result:
                            raise ValueError(f"Product ID {item_data['product_id']} not found")

                        unit_price = float(product_result.price)
                        item_total = unit_price * item_data['quantity']

                        order_item = OrderItem(
                            product_id=item_data['product_id'],
                            quantity=item_data['quantity'],
                            unit_price=unit_price,
                            total_price=item_total,
                        )

                        # Reduce product stock
                        product_result.stock_quantity -= item_data['quantity']

                        subtotal += item_total
                        order_items.append(order_item)

                    # Calculate tax and total
                    tax_rate = 0.10
                    tax = round(subtotal * tax_rate, 2)
                    total = round(subtotal + tax, 2)

                    # Create order
                    new_order = Order(
                        order_number=order_number,
                        customer_id=order_data.customer_id,
                        status="pending",
                        subtotal=subtotal,
                        tax=tax,
                        total=total,
                        shipping_address=order_data.shipping_address,
                        shipping_city=order_data.shipping_city,
                        shipping_state=order_data.shipping_state,
                        shipping_postal_code=order_data.shipping_postal_code,
                        shipping_country=order_data.shipping_country,
                        payment_status="pending",
                        notes=order_data.notes,
                    )

                    new_order.items = order_items
                    self.db.add(new_order)
                    self.results.created_orders += 1
                    self.results.successful_rows += 1

                except Exception as e:
                    self.results.failed_rows += 1
                    self.results.errors.append(
                        f"Row {row_info['index']}: {str(e)}"
                    )
            else:
                self.results.failed_rows += 1
                self.results.errors.append(
                    f"Row {row_info['index']}: {parse_result.error}"
                )

        self._commit_import()
        return self.results