"""Tests for CSV importer result accounting and transaction failures."""

from processing.csv_reader import CsvImporter, CsvImportResult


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
