import pytest

from backend.schemas.job import JobStatus
from backend.services.job_store import (
    InvalidJobIdError,
    JobAlreadyExistsError,
    JobNotFoundError,
    JobStore,
    TASK_SUBDIRECTORIES,
)


def test_create_job_writes_job_json_and_directories(tmp_path):
    store = JobStore(tmp_path)

    metadata = store.create_job(
        job_id="job_test",
        original_filename="notes.pdf",
        input_type="pdf",
        page_count=3,
    )

    assert metadata.job_id == "job_test"
    assert metadata.status == JobStatus.UPLOADED
    assert (tmp_path / "job_test" / "job.json").exists()
    for subdirectory in TASK_SUBDIRECTORIES:
        assert (tmp_path / "job_test" / subdirectory).is_dir()


def test_multiple_jobs_do_not_conflict(tmp_path):
    store = JobStore(tmp_path)

    first = store.create_job()
    second = store.create_job()

    assert first.job_id != second.job_id
    assert (tmp_path / first.job_id).is_dir()
    assert (tmp_path / second.job_id).is_dir()


def test_create_job_rejects_existing_job_id(tmp_path):
    store = JobStore(tmp_path)
    store.create_job(job_id="job_existing")

    with pytest.raises(JobAlreadyExistsError):
        store.create_job(job_id="job_existing")


def test_read_job_returns_saved_metadata(tmp_path):
    store = JobStore(tmp_path)
    store.create_job(
        job_id="job_read",
        original_filename="page.png",
        input_type="image",
        page_count=1,
    )

    metadata = store.read_job("job_read")

    assert metadata.original_filename == "page.png"
    assert metadata.input_type == "image"
    assert metadata.page_count == 1


def test_update_status_accepts_valid_status_and_error_summary(tmp_path):
    store = JobStore(tmp_path)
    store.create_job(job_id="job_status")

    metadata = store.update_status(
        "job_status",
        JobStatus.FAILED,
        error_summary="compile failed",
    )

    assert metadata.status == JobStatus.FAILED
    assert metadata.error_summary == "compile failed"
    assert store.read_job("job_status").status == JobStatus.FAILED


def test_update_status_rejects_invalid_status(tmp_path):
    store = JobStore(tmp_path)
    store.create_job(job_id="job_invalid_status")

    with pytest.raises(ValueError):
        store.update_status("job_invalid_status", "not_a_status")


def test_missing_job_raises_clear_error(tmp_path):
    store = JobStore(tmp_path)

    with pytest.raises(JobNotFoundError):
        store.read_job("job_missing")


@pytest.mark.parametrize(
    "job_id",
    ["../escape", "..", "job/child", "job\\child", "", " job_space"],
)
def test_rejects_path_like_or_unsafe_job_ids(tmp_path, job_id):
    store = JobStore(tmp_path)

    with pytest.raises(InvalidJobIdError):
        store.create_job(job_id=job_id)


def test_update_outputs_merges_output_paths(tmp_path):
    store = JobStore(tmp_path)
    store.create_job(job_id="job_outputs")

    store.update_outputs("job_outputs", {"pdf": "outputs/output.pdf"})
    metadata = store.update_outputs("job_outputs", {"tex": "outputs/main.tex"})

    assert metadata.outputs == {
        "pdf": "outputs/output.pdf",
        "tex": "outputs/main.tex",
    }
