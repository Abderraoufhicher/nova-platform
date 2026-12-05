import importlib.util
import pathlib
import tempfile

SPEC = importlib.util.spec_from_file_location(
    "nova_runner_worker",
    pathlib.Path(__file__).parents[1] / "deploy" / "developer-runner" / "worker.py",
)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def test_rejects_path_traversal():
    try:
        worker._safe_file_path("../escape.py")
    except ValueError:
        pass
    else:
        raise AssertionError("Path traversal accepted")


def test_rejects_absolute_and_non_python_paths():
    for path in ("/tmp/x.py", "app/main.txt", "a/../../b.py"):
        try:
            worker._safe_file_path(path)
        except ValueError:
            continue
        raise AssertionError(f"Unsafe path accepted: {path}")


def test_rejects_too_many_or_empty_files():
    for files in ({}, {f"{i}.py": "pass" for i in range(21)}):
        try:
            worker.execute_job({"job_id": "test-1", "files": files})
        except ValueError:
            continue
        raise AssertionError("Invalid file bundle accepted")


def test_executes_valid_python_without_tests():
    result = worker.execute_job({"job_id": "test-2", "files": {"src/main.py": "answer = 42\n"}})
    assert result["status"] == "passed"
    assert result["phase"] == "smoke"


def test_compile_error_is_reported():
    result = worker.execute_job({"job_id": "test-3", "files": {"src/main.py": "def broken(:\n"}})
    assert result["status"] == "failed"
    assert result["phase"] == "compile"
