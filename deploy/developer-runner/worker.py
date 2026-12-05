#!/usr/bin/env python3
"""Offline, resource-limited NOVA Developer test worker.

This worker consumes JSON jobs from a shared local queue. It has no network
interface. Untrusted Python is executed as uid 65534 in a fresh temporary
directory; the worker itself keeps queue ownership and never passes secrets.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import tempfile
import time
from datetime import datetime, timezone

QUEUE = pathlib.Path(os.getenv("NOVA_DEVELOPER_RUNNER_QUEUE", "/developer-jobs"))
INBOX = QUEUE / "inbox"
OUTBOX = QUEUE / "outbox"
MAX_SOURCE_BYTES = 256 * 1024
MAX_FILES = 20
MAX_RUNTIME_SECONDS = 12
MAX_OUTPUT_BYTES = 16_000


def _safe_file_path(value: str) -> pathlib.PurePosixPath:
    path = pathlib.PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("Unsafe source path")
    if path.suffix != ".py" or len(path.parts) > 5:
        raise ValueError("Only bounded Python source files are accepted")
    return path


def _limits():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (192 * 1024 * 1024, 192 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024, 2 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_NPROC, (8, 8))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute_job(job: dict) -> dict:
    job_id = str(job.get("job_id") or "")
    if not job_id or len(job_id) > 80 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in job_id):
        raise ValueError("Invalid job identifier")
    files = job.get("files")
    if not isinstance(files, dict) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError("A job must contain between 1 and 20 Python files")
    validated = []
    total = 0
    for name, source in files.items():
        safe_path = _safe_file_path(str(name))
        if not isinstance(source, str):
            raise ValueError("Source files must be UTF-8 text")
        encoded = source.encode("utf-8")
        total += len(encoded)
        if total > MAX_SOURCE_BYTES:
            raise ValueError("Source bundle exceeds 256 KiB")
        validated.append((safe_path, encoded))
    if os.geteuid() != 0:
        raise RuntimeError("The isolated runner supervisor must start as root to drop jobs to uid 65534")
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="nova-job-") as temp_dir:
        root = pathlib.Path(temp_dir)
        for relative, content in validated:
            target = root.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            os.chmod(target, 0o666)
            os.chmod(target.parent, 0o777)
        # The job directory is unique, contains no secrets or shared files, and
        # is writable only on the runner's private tmpfs. Keep it root-owned so
        # the supervisor can reliably clean it after the unprivileged child exits.
        os.chmod(root, 0o777)
        # Compile and run only the standard-library unittest discovery entrypoint.
        # -I and -S isolate Python startup; no pip, shell, arbitrary test command,
        # network interface, credentials, or host mounts are exposed to the child.
        compile_result = subprocess.run(
            ["/usr/local/bin/python", "-I", "-S", "-m", "compileall", "-q", str(root)],
            cwd=str(root), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=MAX_RUNTIME_SECONDS,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
            user=65534, group=65534, extra_groups=(), preexec_fn=_limits,
            check=False,
        )
        if compile_result.returncode != 0:
            return {
                "job_id": job_id, "status": "failed", "phase": "compile",
                "exit_code": compile_result.returncode,
                "stdout": compile_result.stdout.decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "stderr": compile_result.stderr.decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
        tests_dir = root / "tests"
        if tests_dir.is_dir():
            command = ["/usr/local/bin/python", "-I", "-S", "-c", "import os,sys,unittest; sys.path.insert(0, os.getcwd()); suite=unittest.defaultTestLoader.discover(\'tests\'); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"]
            phase = "tests"
        else:
            command = ["/usr/local/bin/python", "-I", "-S", "-c", "print('Compilation passed; no tests/ directory supplied')"]
            phase = "smoke"
        try:
            result = subprocess.run(
                command, cwd=str(root), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=MAX_RUNTIME_SECONDS,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                user=65534, group=65534, extra_groups=(), preexec_fn=_limits,
                check=False,
            )
            return {
                "job_id": job_id,
                "status": "passed" if result.returncode == 0 else "failed",
                "phase": phase, "exit_code": result.returncode,
                "stdout": result.stdout.decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "stderr": result.stderr.decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
        except subprocess.TimeoutExpired as exc:
            os.chown(root, 0, 0)
            return {
                "job_id": job_id, "status": "timeout", "phase": phase,
                "exit_code": None,
                "stdout": (exc.stdout or b"").decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "stderr": (exc.stderr or b"").decode("utf-8", "replace")[:MAX_OUTPUT_BYTES],
                "duration_ms": int((time.monotonic() - started) * 1000),
            }


def main():
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    print("NOVA isolated developer runner online", flush=True)
    while True:
        heartbeat_tmp = QUEUE / "worker.heartbeat.tmp"
        heartbeat_tmp.write_text(str(time.time()), encoding="ascii")
        heartbeat_tmp.replace(QUEUE / "worker.heartbeat")
        for path in sorted(INBOX.glob("*.json"))[:4]:
            claimed = path.with_suffix(".working")
            try:
                path.rename(claimed)
            except FileNotFoundError:
                continue
            print(f"Claimed isolated job {claimed.stem}", flush=True)
            try:
                job = json.loads(claimed.read_text(encoding="utf-8"))
                result = execute_job(job)
            except Exception as exc:
                print(f"Rejected isolated job {claimed.stem}: {exc}", flush=True)
                result = {"job_id": claimed.stem, "status": "rejected", "phase": "validation", "error": str(exc)[:500]}
            result["completed_at"] = datetime.now(timezone.utc).isoformat()
            output = OUTBOX / (claimed.stem + ".json")
            temp = output.with_suffix(".tmp")
            temp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            temp.replace(output)
            claimed.unlink(missing_ok=True)
            print(f"Completed isolated job {claimed.stem}: {result.get('status')}", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
