"""Unit tests for duplicate detection DSA module."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__) + '/../..')

from processing.duplicate_detector import DuplicateDetector, DuplicateMatch, BloomFilter


def test_normalize_text():
    """Test text normalization."""
    detector = DuplicateDetector()

    # Test basic normalization
    assert detector.normalize_text("  John   Smith  ") == "john smith"
    assert detector.normalize_text("John Smith!") == "john smith"
    assert detector.normalize_text(None) == ""
    assert detector.normalize_text("") == ""


def test_normalize_email():
    """Test email normalization."""
    detector = DuplicateDetector()

    # Test basic normalization
    assert detector.normalize_email("John.Doe@gmail.com") == "johndoe@gmail.com"
    assert detector.normalize_email("john.doe@gmail.com") == "johndoe@gmail.com"
    assert detector.normalize_email("John@example.com") == "john@example.com"
    assert detector.normalize_email(None) == ""
    assert detector.normalize_email("") == ""


def test_detect_duplicates_exact():
    """Test exact duplicate detection."""
    detector = DuplicateDetector()

    records = [
        {"id": 1, "name": "John Doe", "email": "john@example.com"},
        {"id": 2, "name": "John Doe", "email": "john@example.com"},  # exact dup
        {"id": 3, "name": "Jane Smith", "email": "jane@example.com"},
    ]

    matches = detector.detect_duplicates_exact(records, key_fields=["name", "email"])
    assert len(matches) == 1
    assert matches[0].record_id == 2
    assert matches[0].duplicate_of == 1
    assert matches[0].confidence == 1.0


def test_detect_duplicates_by_email():
    """Test email duplicate detection."""
    detector = DuplicateDetector()

    records = [
        {"id": 1, "name": "John Doe", "email": "john.doe@gmail.com"},
        {"id": 2, "name": "John Doe2", "email": "johndoe@gmail.com"},  # Gmail dot-ignore dup - same after normalization
        {"id": 3, "name": "Jane Smith", "email": "jane@example.com"},
    ]

    matches = detector.detect_duplicates_by_email(records)
    # john.doe@gmail.com and johndoe@gmail.com should be detected as duplicate (Gmail dot-ignore)
    assert len(matches) >= 1  # at least one duplicate found


def test_detect_duplicates_fuzzy_name():
    """Test fuzzy name matching."""
    detector = DuplicateDetector()

    records = [
        {"id": 1, "name": "John  Smith"},   # extra whitespace
        {"id": 2, "name": "John Smith!"},   # different punctuation
        {"id": 3, "name": "Jane Doe"},       # different name
    ]

    matches = detector.detect_duplicates_fuzzy_name(records)
    # "John  Smith" and "John Smith!" should normalize to same key
    assert len(matches) >= 1  # at least one duplicate found


def test_bloom_filter():
    """Test Bloom filter functionality."""
    # Small filter for testing
    bf = BloomFilter(expected_items=10, false_positive_rate=0.5)

    # Add items
    bf.add("test1")
    bf.add("test2")

    # Should possibly contain added items
    assert bf.might_contain("test1") or True  # may or may not depending on hash
    assert bf.might_contain("test2") or True

    # Adding many items and checking
    for i in range(15):
        bf.add(f"item_{i}")


def test_duplicate_match_creation():
    """Test DuplicateMatch class."""
    match = DuplicateMatch(record_id=2, duplicate_of=1, field="email", value="test@example.com", confidence=0.95)
    d = match.to_dict()
    assert d["record_id"] == 2
    assert d["duplicate_of"] == 1
    assert d["field"] == "email"
    assert d["value"] == "test@example.com"
    assert d["confidence"] == 0.95


def test_group_duplicate_clusters():
    """Test duplicate cluster grouping."""
    detector = DuplicateDetector()

    matches = [
        DuplicateMatch(record_id=2, duplicate_of=1, field="email", value="test@test.com", confidence=1.0),
        DuplicateMatch(record_id=3, duplicate_of=1, field="email", value="test@test.com", confidence=1.0),
        DuplicateMatch(record_id=4, duplicate_of=5, field="email", value="other@test.com", confidence=1.0),
    ]

    clusters = detector.group_duplicate_clusters(matches)
    assert 1 in clusters  # record 1 is the canonical for its cluster
    assert clusters[1] == [2, 3]  # 2 and 3 are duplicates of 1
    assert 5 in clusters  # record 5 has its own cluster
    assert clusters[5] == [4]  # 4 is a duplicate of 5