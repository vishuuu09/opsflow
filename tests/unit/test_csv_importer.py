"""Tests for CSV importer result accounting and transaction failures."""

import pytest

from processing.csv_reader import CsvImporter, CsvImportResult, CsvReader


class FakeSession:
    def __init__(self, fail_commit=False):
        self.fail_commit = fail_commit
        self.rolled_back = False

    def commit(self):
        if self.fail_commit:
            raise RuntimeError("database unavailable")

    def rollback(self):
        self.rolled_back = True


def test_import_results_are_reset_for_each_operation():
    importer = CsvImporter(FakeSession())
    importer.results.total_rows = 10
    importer.results.successful_rows = 8
    importer.results.failed_rows = 2
    importer.results.created_customers = 5

    importer._start_import()

    assert importer.results.total_rows == 0
    assert importer.results.successful_rows == 0
    assert importer.results.failed_rows == 0
    assert importer.results.created_customers == 0
    assert importer.results.errors == []
    assert importer.results.processed_rows == []


@pytest.mark.parametrize("operation", ["import_customers", "import_products", "import_orders"])
def test_each_import_operation_starts_with_fresh_results(monkeypatch, operation):
    monkeypatch.setattr(CsvReader, "read_file", lambda _path: [])
    importer = CsvImporter(FakeSession())
    importer.results.total_rows = 99
    importer.results.successful_rows = 99
    importer.results.created_customers = 10
    importer.results.created_products = 10
    importer.results.created_orders = 10

    method = getattr(importer, operation)
    if operation == "import_orders":
        result = method("unused.csv", existing_customers={}, existing_products={})
    else:
        result = method("unused.csv")

    assert result.total_rows == 0
    assert result.successful_rows == 0
    assert result.created_customers == 0
    assert result.created_products == 0
    assert result.created_orders == 0


def test_empty_order_items_are_rejected():
    result = CsvReader.parse_order_row(
        {"customer_id": "1", "items": ""},
        row_index=0,
        customers={1: object()},
        products={},
    )

    assert result.success is False
    assert "at least one item" in result.error


def test_empty_entry_between_order_items_is_rejected():
    result = CsvReader.parse_order_row(
        {"customer_id": "1", "items": "2:1,,3:1"},
        row_index=0,
        customers={1: object()},
        products={2: object(), 3: object()},
    )

    assert result.success is False
    assert "empty item entry" in result.error


def test_commit_failure_rolls_back_and_marks_all_rows_failed():
    session = FakeSession(fail_commit=True)
    importer = CsvImporter(session)
    importer.results = CsvImportResult()
    importer.results.total_rows = 4
    importer.results.successful_rows = 3
    importer.results.failed_rows = 1
    importer.results.created_customers = 2

    importer._commit_import()

    assert session.rolled_back is True
    assert importer.results.successful_rows == 0
    assert importer.results.failed_rows == 4
    assert importer.results.created_customers == 0
    assert len(importer.results.errors) == 1
    assert "all rows rolled back" in importer.results.errors[0]


def test_commit_success_keeps_import_counts():
    importer = CsvImporter(FakeSession())
    importer.results.total_rows = 3
    importer.results.successful_rows = 2
    importer.results.failed_rows = 1
    importer.results.created_products = 2

    importer._commit_import()

    assert importer.results.successful_rows == 2
    assert importer.results.failed_rows == 1
    assert importer.results.created_products == 2
    assert importer.results.errors == []
