"""Data Transformer module for OpsFlow.

Cleans and transforms raw CSV records into database-ready dictionaries.
Part of the data processing pipeline.
"""

from typing import List, Dict, Any, Optional, Callable
from datetime import datetime


class Transformer:
    """Transforms raw records into normalized, database-ready data.

    Pipeline pattern: a sequence of transformation functions applied
    to each record, each transforming or validating the data.
    """

    def __init__(self):
        self._steps: List[Callable[[Dict[str, Any]], Dict[str, Any]]] = []

    def add_step(self, step: Callable[[Dict[str, Any]], Dict[str, Any]]) -> "Transformer":
        """Add a transformation step to the pipeline."""
        self._steps.append(step)
        return self  # allow chaining

    def transform(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply all steps to every record.

        Time complexity: O(n * s) where n = records, s = number of steps
        """
        result = []
        for record in records:
            current = dict(record)
            for step in self._steps:
                current = step(current)
            result.append(current)
        return result

    def transform_one(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Apply all steps to a single record."""
        current = dict(record)
        for step in self._steps:
            current = step(current)
        return current


class Cleaners:
    """Reusable record cleaning functions."""

    @staticmethod
    def trim_strings(record: Dict[str, Any]) -> Dict[str, Any]:
        """Trim whitespace on all string fields."""
        for key, value in record.items():
            if isinstance(value, str):
                record[key] = value.strip()
        return record

    @staticmethod
    def empty_to_none(record: Dict[str, Any]) -> dict:
        """Convert empty strings to None for optional fields."""
        for key, value in record.items():
            if value == "":
                record[key] = None
        return record

    @staticmethod
    def normalize_name_case(record: Dict[str, Any]) -> Dict[str, Any]:
        """Convert name fields to title case."""
        for key in ("name", "city", "state", "country"):
            if key in record and isinstance(record[key], str) and record[key]:
                record[key] = record[key].title()
        return record

    @staticmethod
    def normalize_phone(record: Dict[str, Any]) -> Dict[str, Any]:
        """Keep digits, leading +, and dashes in phone numbers."""
        import re
        key = "phone"
        if key in record and isinstance(record[key], str):
            cleaned = re.sub(r"[^\d+\-\s()]", "", record[key])
            record[key] = cleaned.strip() or None
        return record

    @staticmethod
    def parse_bool_fields(record: Dict[str, Any]) -> Dict[str, Any]:
        """Convert common boolean strings to real booleans."""
        mapping = {
            "true": True, "false": False,
            "yes": True, "no": False,
            "1": True, "0": False,
            "": False,
        }
        for key in ("is_active", "is_featured"):
            if key in record and isinstance(record[key], str):
                record[key] = mapping.get(record[key].strip().lower(), False)
        return record

    @staticmethod
    def parse_float_fields(record: Dict[str, Any]) -> Dict[str, Any]:
        """Convert price-like string fields to floats."""
        for key in ("price", "cost_price"):
            if key in record and isinstance(record[key], str):
                try:
                    record[key] = float(record[key])
                except (TypeError, ValueError):
                    record[key] = None
        return record

    @staticmethod
    def parse_int_fields(record: Dict[str, Any]) -> Dict[str, Any]:
        """Convert count-like string fields to ints."""
        for key in ("stock_quantity", "quantity"):
            if key in record and record[key] not in (None, ""):
                try:
                    record[key] = int(str(record[key]).strip())
                except (TypeError, ValueError):
                    record[key] = None
        return record


class Transformers:
    """Factory methods returning preconfigured transformer pipelines."""

    @staticmethod
    def customer_transformer() -> Transformer:
        """Transformer pipeline for customer records."""
        t = Transformer()
        t.add_step(Cleaners.trim_strings)
        t.add_step(Cleaners.empty_to_none)
        t.add_step(Cleaners.normalize_name_case)
        t.add_step(Cleaners.normalize_phone)
        return t

    @staticmethod
    def product_transformer() -> Transformer:
        """Transformer pipeline for product records."""
        t = Transformer()
        t.add_step(Cleaners.trim_strings)
        t.add_step(Cleaners.empty_to_none)
        t.add_step(Cleaners.normalize_name_case)
        t.add_step(Cleaners.parse_bool_fields)
        t.add_step(Cleaners.parse_float_fields)
        t.add_step(Cleaners.parse_int_fields)
        return t

    @staticmethod
    def order_transformer() -> Transformer:
        """Transformer pipeline for order records."""
        t = Transformer()
        t.add_step(Cleaners.trim_strings)
        t.add_step(Cleaners.empty_to_none)
        t.add_step(Cleaners.parse_int_fields)
        return t