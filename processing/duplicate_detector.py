"""Duplicate Detection module for OpsFlow.

Detects duplicate records using efficient DSA-based approaches:
- Hash sets for O(1) duplicate detection
- Normalized keys for fuzzy matching
- Grouping of duplicate clusters
"""

import hashlib
import re
from typing import List, Dict, Any, Optional, Set, Iterable
from collections import defaultdict


class DuplicateMatch:
    """Represents a duplicate match between two records."""

    def __init__(self, record_id: int, duplicate_of: int, field: str,
                 value: Any, confidence: float = 1.0):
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
    """Detector for duplicate records using hash maps and sets.

    Time complexity: O(n) for exact-match detection using hash sets.
    Space complexity: O(n) for storing seen keys.
    """

    @staticmethod
    def normalize_text(value: Optional[str]) -> str:
        """Normalize text for fuzzy comparison.

        Lowercases, strips, collapses whitespace, and removes punctuation.

        Time complexity: O(len(value))
        """
        if value is None:
            return ""
        value = value.lower().strip()
        value = re.sub(r"\s+", " ", value)
        value = re.sub(r"[^\w\s@.]", "", value)
        return value

    @staticmethod
    def normalize_email(value: Optional[str]) -> str:
        """Normalize an email address.

        Lowercases and trims. Gmail-style dots are ignored for matching.
        """
        if value is None:
            return ""
        value = value.lower().strip()
        local, _, domain = value.partition("@")
        if not domain:
            return value
        # Ignore dots in the local part for common providers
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
        """Detect exact duplicates based on one or more key fields.

        Builds a hash map of normalized key -> first record id.
        Any later record with the same key is reported as a duplicate.

        Time complexity:  O(n * k) where k = number of key fields
        Space complexity: O(n)

        Args:
            records: List of record dicts (or objects)
            key_fields: Fields that jointly identify a record
            id_field: Field holding the unique id

        Returns:
            List of DuplicateMatch instances
        """
        seen: Dict[str, int] = {}
        matches: List[DuplicateMatch] = []

        for record in records:
            record_id = self._get(record, id_field)
            key = self._composite_key(record, key_fields)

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
        """Detect duplicate customers by normalized email.

        Time complexity:  O(n)
        Space complexity: O(n)
        """
        seen: Dict[str, int] = {}
        matches: List[DuplicateMatch] = []

        for record in records:
            record_id = self._get(record, id_field)
            email = self.normalize_email(self._get(record, "email"))

            if not email:
                continue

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
        """Detect likely duplicates by normalized name (optionally within groups).

        Example: 'john  smith' and 'John Smith!' normalize to the same key.

        Time complexity:  O(n) with grouping, O(n * g) worst case per group
        Space complexity: O(n)
        """
        group_extra_fields = group_extra_fields or []
        groups: Dict[str, List[int]] = defaultdict(list)
        name_by_id: Dict[int, Any] = {}

        for record in records:
            record_id = self._get(record, id_field)
            name = self.normalize_text(self._get(record, name_field))
            if not name:
                continue
            group_key = name
            for extra in group_extra_fields:
                group_key += f"|{self.normalize_text(self._get(record, extra))}"
            groups[group_key].append(record_id)
            name_by_id[record_id] = name

        matches: List[DuplicateMatch] = []
        for key, ids in groups.items():
            if len(ids) < 2:
                continue
            # Keep the first record as canonical, mark the rest as duplicates
            canonical = ids[0]
            for dup_id in ids[1:]:
                matches.append(
                    DuplicateMatch(
                        record_id=dup_id,
                        duplicate_of=canonical,
                        field=name_field,
                        value=name_by_id[dup_id],
                        confidence=0.8,
                    )
                )

        return matches

    def group_duplicate_clusters(
        self, matches: List[DuplicateMatch]
    ) -> Dict[int, List[int]]:
        """Group duplicate matches into clusters keyed by canonical record id.

        Time complexity:  O(m) where m = number of matches
        Space complexity: O(m)
        """
        clusters: Dict[int, Set[int]] = defaultdict(set)
        for match in matches:
            clusters[match.duplicate_of].add(match.record_id)
        return {canonical: sorted(dups) for canonical, dups in clusters.items()}

    def hash_record(self, record: Dict[str, Any], fields: List[str]) -> str:
        """Create a stable hash for a record based on selected fields.

        Useful for change detection and fast comparison.

        Time complexity: O(total length of field values)
        """
        normalized = "|".join(
            self.normalize_text(str(self._get(record, f))) for f in fields
        )
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get(record: Any, field: str) -> Any:
        """Get a field from either a dict or an object."""
        if isinstance(record, dict):
            return record.get(field)
        return getattr(record, field, None)

    def _composite_key(
        self, record: Any, key_fields: List[str]
    ) -> str:
        """Build a normalized composite key from multiple fields."""
        return "|".join(
            self.normalize_text(str(self._get(record, f))) for f in key_fields
        )


class BloomFilter:
    """A simple Bloom filter for fast approximate membership testing.

    Used to cheaply pre-filter records that definitely are NOT duplicates
    before running exact matching.

    Time complexity: O(k) per add/check (k = number of hash functions)
    Space complexity: O(m) bits
    """

    def __init__(self, expected_items: int = 10_000,
                 false_positive_rate: float = 0.01):
        # Optimal size: m = -n * ln(p) / (ln(2)^2)
        size = self._optimal_size(expected_items, false_positive_rate)
        self.size = max(size, 8)
        self.hash_count = self._optimal_hash_count(
            self.size, expected_items
        )
        self.bits = bytearray(self.size // 8 + 1)

    @staticmethod
    def _optimal_size(n: int, p: float) -> int:
        import math
        return int(-n * math.log(p) / (math.log(2) ** 2))

    @staticmethod
    def _optimal_hash_count(m: int, n: int) -> int:
        import math
        if n == 0:
            return 1
        return max(1, int((m / n) * math.log(2)))

    def _hashes(self, item: str) -> Iterable[int]:
        """Generate hash positions for an item (double hashing)."""
        digest = hashlib.sha256(item.encode("utf-8")).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:16], "big") | 1
        for i in range(self.hash_count):
            yield (h1 + i * h2) % self.size

    def add(self, item: str) -> None:
        """Add an item to the filter."""
        for pos in self._hashes(item):
            self.bits[pos // 8] |= 1 << (pos % 8)

    def might_contain(self, item: str) -> bool:
        """Check whether an item might be in the filter.

        False positives are possible; false negatives never occur.
        """
        return all(
            self.bits[pos // 8] & (1 << (pos % 8))
            for pos in self._hashes(item)
        )
