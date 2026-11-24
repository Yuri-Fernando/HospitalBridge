from hospitalbridge.transform import canonical
from scripts.generate_synthetic import make_batches


def test_generated_dataset_is_deterministic():
    assert make_batches(40, 3) == make_batches(40, 3)
    assert make_batches(40, 3) != make_batches(40, 4)


def test_generated_contracts_and_batch_bounds():
    batches = make_batches(245, 42, 80)
    assert sum(len(batch["records"]) for _, batch in batches) == 245
    for source, batch in batches:
        assert 1 <= len(batch["records"]) <= 80
        for record in batch["records"]:
            canonical(source, record)


def test_reject_invalid_generator_request():
    import pytest
    with pytest.raises(ValueError):
        make_batches(0)
    with pytest.raises(ValueError):
        make_batches(10, max_batch=101)


def test_ingest_manifest_ignores_stale_generated_batches(tmp_path):
    from scripts.generate_synthetic import write_batches
    from scripts.ingest_batches import batch_paths

    write_batches(tmp_path, count=240, seed=42)
    assert len(batch_paths(tmp_path)) == 4
    write_batches(tmp_path, count=1, seed=42)
    assert len(list(tmp_path.glob("erp_*_batch_*.json"))) == 4
    assert [path.name for path in batch_paths(tmp_path)] == ["erp_a_batch_001.json"]
