"""Tests of the test double itself, not of ScanJobRepository's MySQL queries."""
from memory_queue import MemoryScanJobRepository


def test_memory_queue_claims_the_oldest_job():
    # Arrange
    older = {"id": 2, "status": "queued", "created_at": "2026-11-22 08:00:00"}
    newer = {"id": 1, "status": "queued", "created_at": "2026-11-22 12:00:00"}
    repository = MemoryScanJobRepository([newer, older])

    # Act
    claimed = repository.claim_next()

    # Assert
    assert claimed["id"] == 2
    assert older["status"] == "processing"
    assert newer["status"] == "queued"


def test_memory_queue_does_not_claim_a_processing_job():
    # Arrange
    job = {"id": 3, "status": "queued"}
    repository = MemoryScanJobRepository([job])
    repository.claim_next()

    # Act
    second = repository.claim_next()

    # Assert
    assert second is None
    assert job["status"] == "processing"


def test_memory_queue_returns_nothing_when_empty():
    # Arrange
    repository = MemoryScanJobRepository([])

    # Act
    claimed = repository.claim_next()

    # Assert
    assert claimed is None
