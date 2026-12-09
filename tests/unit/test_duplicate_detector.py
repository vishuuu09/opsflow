"""Unit tests for duplicate detection and Bloom-filter DSA modules."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__) + "/../..")

from processing.duplicate_detector import (
    BloomFilter,
    DuplicateDetector,
    DuplicateMatch,
)


def test_normalize_text():
    detector = DuplicateDetector()
    assert detector.normalize_text("  John   Smith  ") == "john smith"
    assert detector.normalize_text("John Smith!") == "john smith"
    assert detector.normalize_text(None) == ""
    assert detector.normalize_text("") == ""
    assert detector.normalize_text(123) == "123"


def test_normalize_email():
    detector = DuplicateDetector()
    assert detector.normalize_email("John.Doe@gmail.com") == "johndoe@gmail.com"
    assert detector.normalize_email("john.doe@gmail.com") == "johndoe@gmail.com"
    assert detector.normalize_email("John@example.com") == "john@example.com"
    assert detector.normalize_email(None) == ""
    assert detector.normalize_email("") == ""
    assert detector.normalize_email("not-an-email") == "not-an-email"


def test_detect_duplicates_exact():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "name": "John Doe", "email": "john@example.com"},
        {"id": 2, "name": "John Doe", "email": "john@example.com"},
        {"id": 3, "name": "Jane Smith", "email": "jane@example.com"},
    ]

    matches = detector.detect_duplicates_exact(records, key_fields=["name", "email"])
    assert len(matches) == 1
    assert matches[0].record_id == 2
    assert matches[0].duplicate_of == 1
    assert matches[0].confidence == 1.0


def test_exact_duplicate_detection_ignores_empty_keys():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "email": None},
        {"id": 2, "email": ""},
        {"id": 3, "email": "same@example.com"},
        {"id": 4, "email": "same@example.com"},
    ]

    matches = detector.detect_duplicates_exact(records, key_fields=["email"])
    assert [(match.record_id, match.duplicate_of) for match in matches] == [(4, 3)]


def test_exact_composite_keys_do_not_collide_on_delimiters():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "first": "a|b", "second": "c"},
        {"id": 2, "first": "a", "second": "b|c"},
        {"id": 3, "first": "a|b", "second": "c"},
    ]

    matches = detector.detect_duplicates_exact(
        records, key_fields=["first", "second"]
    )
    assert [(match.record_id, match.duplicate_of) for match in matches] == [(3, 1)]


def test_exact_detection_requires_key_fields():
    with pytest.raises(ValueError, match="key_fields"):
        DuplicateDetector().detect_duplicates_exact([{"id": 1}], key_fields=[])


def test_detect_duplicates_by_email():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "email": "john.doe@gmail.com"},
        {"id": 2, "email": "johndoe@gmail.com"},
        {"id": 3, "email": ""},
        {"id": 4, "email": None},
    ]

    matches = detector.detect_duplicates_by_email(records)
    assert len(matches) == 1
    assert matches[0].record_id == 2
    assert matches[0].duplicate_of == 1


def test_detect_duplicates_fuzzy_name():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "name": "John  Smith"},
        {"id": 2, "name": "John Smith!"},
        {"id": 3, "name": "Jane Doe"},
        {"id": 4, "name": ""},
    ]

    matches = detector.detect_duplicates_fuzzy_name(records)
    assert len(matches) == 1
    assert matches[0].record_id == 2
    assert matches[0].duplicate_of == 1


def test_fuzzy_matching_can_scope_by_extra_fields():
    detector = DuplicateDetector()
    records = [
        {"id": 1, "name": "Alex Kim", "city": "Hyderabad"},
        {"id": 2, "name": "Alex Kim", "city": "Mumbai"},
        {"id": 3, "name": "Alex Kim", "city": "Hyderabad"},
    ]

    matches = detector.detect_duplicates_fuzzy_name(
        records, group_extra_fields=["city"]
    )
    assert [(match.record_id, match.duplicate_of) for match in matches] == [(3, 1)]


def test_bloom_filter_never_misses_inserted_items():
    bloom = BloomFilter(expected_items=100, false_positive_rate=0.01)
    inserted = [f"customer-{index}" for index in range(100)]

    for item in inserted:
        bloom.add(item)

    assert all(bloom.might_contain(item) for item in inserted)
    assert bloom.items_added == 100
    assert bloom.size >= 8
    assert bloom.hash_count >= 1


def test_bloom_filter_allows_false_positives_without_false_negatives():
    bloom = BloomFilter(expected_items=10, false_positive_rate=0.1)
    bloom.add("known-record")

    assert bloom.might_contain("known-record")
    # An absent item may return either result; false positives are permitted.
    assert isinstance(bloom.might_contain("not-inserted"), bool)


@pytest.mark.parametrize(
    "expected_items,false_positive_rate,error",
    [
        (0, 0.01, ValueError),
        (-1, 0.01, ValueError),
        (10, 0, ValueError),
        (10, 1, ValueError),
        (10, -0.1, ValueError),
        (10, 1.1, ValueError),
        (1.5, 0.01, TypeError),
    ],
)
def test_bloom_filter_rejects_invalid_configuration(
    expected_items, false_positive_rate, error
):
    with pytest.raises(error):
        BloomFilter(expected_items, false_positive_rate)


def test_bloom_filter_rejects_non_string_items():
    bloom = BloomFilter(expected_items=10)
    with pytest.raises(TypeError, match="strings"):
        bloom.add(123)


def test_duplicate_match_creation():
    match = DuplicateMatch(
        record_id=2,
        duplicate_of=1,
        field="email",
        value="test@example.com",
        confidence=0.95,
    )
    data = match.to_dict()
    assert data == {
        "record_id": 2,
        "duplicate_of": 1,
        "field": "email",
        "value": "test@example.com",
        "confidence": 0.95,
    }


def test_group_duplicate_clusters():
    detector = DuplicateDetector()
    matches = [
        DuplicateMatch(2, 1, "email", "test@test.com", 1.0),
        DuplicateMatch(3, 1, "email", "test@test.com", 1.0),
        DuplicateMatch(4, 5, "email", "other@test.com", 1.0),
    ]

    clusters = detector.group_duplicate_clusters(matches)
    assert clusters == {1: [2, 3], 5: [4]}


def test_hash_record_is_stable_and_field_boundary_safe():
    detector = DuplicateDetector()
    first = {"left": "a|b", "right": "c"}
    second = {"left": "a", "right": "b|c"}

    assert detector.hash_record(first, ["left", "right"]) == detector.hash_record(
        {"left": "a|b", "right": "c"}, ["left", "right"]
    )
    assert detector.hash_record(first, ["left", "right"]) != detector.hash_record(
        second, ["left", "right"]
    )
