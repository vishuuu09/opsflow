"""Duplicate Detection module for OpsFlow.

Detects duplicate records using efficient DSA-based approaches:
- Hash maps for O(1) average-time exact duplicate detection
- Normalized keys for fuzzy matching
- Bloom filters for memory-efficient approximate membership checks
- Grouping of duplicate clusters
"""

import hashlib
import json
import math
import re
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


class DuplicateMatch:
    """Represents a duplicate match between two records."""

    def __init__(
        self,
        record_id: int,
        duplicate_of: int,
        field: str,
        value: Any,
        confidence: float = 1.0,
    ):
        self.record_id = record_id
        self.duplicate_of = duplicate_of
        self.field = field
        self.value = value
        self.confidence = confidence

    def __repr__(self) -> str:
        return (
            f"DuplicateMatch(record_id={self.record_id}, "
            f"duplicate_of={self.duplicate_of}, field={self.field!r}, "
            f"confidence={self.confidence})"
        )

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "duplicate_of": self.duplicate_of,
            "field": self.field,
            "value": self.value,
            "confidence": self.confidence,
        }


class DuplicateDetector:
    """Detect duplicate records with hash-based algorithms.

    Exact matching takes O(n * k) average time, where n is the number
    of records and k is the number of selected key fields. It uses O(n)
    additional space for the hash map.
    """

    @staticmethod
    def normalize_text(value: Any) -> str:
        """Normalize values for comparison in a consistent, null-safe way."""
        if value is None:
            return ""
        normalized = str(value).lower().strip()
        normalized = re.sub(r"\s+", " ", normalized)
        return re.sub(r"[^\w\s@.]", "", normalized)

    @staticmethod
    def normalize_email(value: Optional[str]) -> str:
        """Lowercase and trim email addresses; ignore dots for Gmail aliases."""
        if value is None:
            return ""
        value = str(value).lower().strip()
        if not value:
            return ""
        local, separator, domain = value.partition("@")
        if not separator or not domain:
            return value
        if domain in ("gmail.com", "googlemail.com"):
            local = local.replace(".", "")
            domain = "gmail.com"
        return f"{local}@{domain}"

    def detect_duplicates_exact(
        self,
        records: List[Dict[str, Any]],
        key_fields: List[str],
        id_field: str = "id",
    ) -> List[DuplicateMatch]:
        """Find exact duplicates using a normalized tuple as a hash-map key.

        Empty composite keys are ignored so unrelated records with missing
        identifying data are not incorrectly grouped together. Tuples avoid
        collisions that can occur when fields are joined with a delimiter.
        """
        if not key_fields:
            raise ValueError("key_fields must contain at least one field")

        seen: Dict[Tuple[str, ...], Any] = {}
        matches: List[DuplicateMatch] = []

        for record in records:
            key = tuple(
                self.normalize_text(self._get(record, field))
                for field in key_fields
            )
            if not any(key):
                continue

            record_id = self._get(record, id_field)
            if key in seen:
                matches.append(
                    DuplicateMatch(
                        record_id=record_id,
                        duplicate_of=seen[key],
                        field="+".join(key_fields),
                        value=key,
                        confidence=1.0,
                    )
                )
            else:
                seen[key] = record_id

        return matches

    def detect_duplicates_by_email(
        self, records: List[Dict[str, Any]], id_field: str = "id"
    ) -> List[DuplicateMatch]:
        """Detect duplicate customers by normalized email in O(n) average time."""
        seen: Dict[str, Any] = {}
        matches: List[DuplicateMatch] = []

        for record in records:
            email = self.normalize_email(self._get(record, "email"))
            if not email:
                continue

            record_id = self._get(record, id_field)
            if email in seen:
                matches.append(
                    DuplicateMatch(
                        record_id=record_id,
                        duplicate_of=seen[email],
                        field="email",
                        value=email,
                        confidence=0.95,
                    )
                )
            else:
                seen[email] = record_id

        return matches

    def detect_duplicates_fuzzy_name(
        self,
        records: List[Dict[str, Any]],
        name_field: str = "name",
        id_field: str = "id",
        group_extra_fields: Optional[List[str]] = None,
    ) -> List[DuplicateMatch]:
        """Group records with matching normalized names and optional fields."""
        group_extra_fields = group_extra_fields or []
        groups: Dict[Tuple[str, ...], List[Tuple[Any, str]]] = defaultdict(list)

        for record in records:
            name = self.normalize_text(self._get(record, name_field))
            if not name:
                continue
            group_key = (name,) + tuple(
                self.normalize_text(self._get(record, field))
                for field in group_extra_fields
            )
            groups[group_key].append((self._get(record, id_field), name))

        matches: List[DuplicateMatch] = []
        for grouped_records in groups.values():
            if len(grouped_records) < 2:
                continue
            canonical_id = grouped_records[0][0]
            for duplicate_id, normalized_name in grouped_records[1:]:
                matches.append(
                    DuplicateMatch(
                        record_id=duplicate_id,
                        duplicate_of=canonical_id,
                        field=name_field,
                        value=normalized_name,
                        confidence=0.8,
                    )
                )
        return matches

    def group_duplicate_clusters(
        self, matches: List[DuplicateMatch]
    ) -> Dict[int, List[int]]:
        """Group duplicate matches by their canonical record id."""
        clusters: Dict[int, Set[int]] = defaultdict(set)
        for match in matches:
            clusters[match.duplicate_of].add(match.record_id)
        return {
            canonical: sorted(duplicates)
            for canonical, duplicates in clusters.items()
        }

    def hash_record(self, record: Dict[str, Any], fields: List[str]) -> str:
        """Create an unambiguous SHA-256 fingerprint for selected fields."""
        normalized = [
            self.normalize_text(self._get(record, field))
            for field in fields
        ]
        payload = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _get(record: Any, field: str) -> Any:
        """Read a field from either a dictionary or an object."""
        if isinstance(record, dict):
            return record.get(field)
        return getattr(record, field, None)


class BloomFilter:
    """Memory-efficient probabilistic membership filter.

    A Bloom filter can return false positives, but correctly implemented
    filters never return false for an item that has already been added.
    """

    def __init__(
        self,
        expected_items: int = 10_000,
        false_positive_rate: float = 0.01,
    ):
        if not isinstance(expected_items, int) or isinstance(expected_items, bool):
            raise TypeError("expected_items must be a positive integer")
        if expected_items <= 0:
            raise ValueError("expected_items must be greater than zero")
        if not isinstance(false_positive_rate, (int, float)):
            raise TypeError("false_positive_rate must be a number")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.expected_items = expected_items
        self.false_positive_rate = float(false_positive_rate)
        self.size = max(
            8, self._optimal_size(expected_items, self.false_positive_rate)
        )
        self.hash_count = self._optimal_hash_count(self.size, expected_items)
        self.bits = bytearray((self.size + 7) // 8)
        self.items_added = 0

    @staticmethod
    def _optimal_size(n: int, p: float) -> int:
        """Calculate the optimal bit count: m = -n ln(p) / (ln(2)^2)."""
        return math.ceil(-n * math.log(p) / (math.log(2) ** 2))

    @staticmethod
    def _optimal_hash_count(m: int, n: int) -> int:
        """Calculate the near-optimal number of hash functions."""
        return max(1, round((m / n) * math.log(2)))

    def _hashes(self, item: str) -> Iterable[int]:
        """Yield bit positions using deterministic double hashing."""
        if not isinstance(item, str):
            raise TypeError("BloomFilter items must be strings")
        digest = hashlib.sha256(item.encode("utf-8")).digest()
        hash_one = int.from_bytes(digest[:8], "big")
        hash_two = int.from_bytes(digest[8:16], "big") | 1
        for index in range(self.hash_count):
            yield (hash_one + index * hash_two) % self.size

    def add(self, item: str) -> None:
        """Insert an item into the filter."""
        for position in self._hashes(item):
            self.bits[position // 8] |= 1 << (position % 8)
        self.items_added += 1

    def might_contain(self, item: str) -> bool:
        """Return False only when the item is definitely absent."""
        return all(
            self.bits[position // 8] & (1 << (position % 8))
            for position in self._hashes(item)
        )
