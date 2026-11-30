"""A local stand-in for the Hugging Face Jobs service (#5398): a small HTTP server that answers the routes `HfJobsTarget` uses
(who am I, hardware and prices, start a job, list, inspect, logs, cancel), so the REAL `huggingface_hub` client drives
Fichero's target end to end with nothing sent to Hugging Face and nothing spent. Only the bucket file transfer, which is
Hugging Face's own storage protocol, is replaced: `StandInApi` keeps the buckets as folders on disk. A test finishes a job by
hand (`finish`) to stand in for the hardware running it."""
from __future__ import annotations

import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from huggingface_hub import HfApi

ACCOUNT = "tester"
HARDWARE = [{"name": "t4-small", "prettyName": "Nvidia T4 - small", "cpu": "4 vCPU", "ram": "15 GB", "ephemeralStorage": "50 GB",
             "accelerator": None, "unitCostMicroUSD": 167, "unitCostUSD": 0.000167, "unitLabel": "minute"}]


class StandIn:
    """The service's state and its server. `whoami` is what the token is said to be; `jobs` maps id to the job as JSON."""

    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}
        self.logs: dict[str, list[str]] = {}
        self.started: list[dict[str, Any]] = []
        self.whoami: dict[str, Any] = {"name": ACCOUNT, "type": "user", "auth": {"accessToken": {"role": "write"}}}
        self.whoami_status = 200
        self.create_refusal: tuple[int, str] | None = None  # e.g. (402, 'no credits') on starting a job
        self.drop_connection = False  # the next request on a job route is cut off
        self.on_start: Any = None  # called with (job_id, body) when a job starts: a test's stand-in for the hardware running it
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def _send(self, body: Any, status: int = 200, content_type: str = "application/json") -> None:
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                path = self.path.split("?")[0].strip("/").split("/")
                if path == ["api", "whoami-v2"]:
                    return self._send(outer.whoami, outer.whoami_status)
                if path == ["api", "jobs", "hardware"]:
                    return self._send(HARDWARE)
                if outer.drop_connection and path[:2] == ["api", "jobs"] and len(path) >= 3 and path[2] != "hardware":
                    self.connection.close()
                    return None
                if path[:2] == ["api", "jobs"] and len(path) == 3:
                    return self._send(list(outer.jobs.values()))
                if path[:2] == ["api", "jobs"] and len(path) == 4:
                    return self._send(outer.jobs[path[3]]) if path[3] in outer.jobs else self._send({"error": "no such job"}, 404)
                if path[:2] == ["api", "jobs"] and len(path) == 5 and path[4] == "logs":
                    lines = outer.logs.get(path[3], [])
                    return self._send("".join("data: " + json.dumps({"data": ln, "timestamp": "2026-11-30T00:00:00Z"}) + "\n\n"
                                              for ln in lines), content_type="text/event-stream")
                self._send({"error": f"stand-in has no route {self.path}"}, 404)

            def do_POST(self) -> None:
                path = self.path.split("?")[0].strip("/").split("/")
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if path[:2] == ["api", "jobs"] and len(path) == 3 and outer.create_refusal:
                    return self._send({"error": outer.create_refusal[1]}, outer.create_refusal[0])
                if path[:2] == ["api", "jobs"] and len(path) == 3:
                    job_id = f"job{len(outer.jobs) + 1:04d}"
                    outer.started.append(body)
                    outer.jobs[job_id] = {"id": job_id, "createdAt": "2026-11-30T00:00:00Z", "flavor": body.get("flavor"),
                                          "labels": body.get("labels"), "volumes": body.get("volumes"), "command": body.get("command"),
                                          "arguments": body.get("arguments"), "status": {"stage": "RUNNING", "message": None},
                                          "owner": {"id": "u1", "name": path[2], "type": "user"}}
                    outer.logs[job_id] = ["===== Job started =====", "starting"]
                    if outer.on_start:
                        outer.on_start(job_id, body)
                    return self._send(outer.jobs[job_id])
                if path[:2] == ["api", "jobs"] and len(path) == 5 and path[4] == "cancel":
                    outer.finish(path[3], "CANCELED")
                    return self._send({})
                self._send({"error": f"stand-in has no route {self.path}"}, 404)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.endpoint = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def finish(self, job_id: str, stage: str, message: str | None = None, log: list[str] | None = None) -> None:
        """The job ends in `stage` (COMPLETED, ERROR, CANCELED), with an optional last message and log lines."""
        self.jobs[job_id]["status"] = {"stage": stage, "message": message}
        self.logs[job_id].extend(log or [])

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


class StandInApi(HfApi):
    """The real client pointed at the stand-in; buckets are folders under `root`."""

    def __init__(self, endpoint: str, root: Path) -> None:
        super().__init__(endpoint=endpoint)
        self.root = root

    def create_bucket(self, bucket_id: str, *args: Any, **kwargs: Any) -> str:  # noqa: ARG002
        (self.root / bucket_id).mkdir(parents=True, exist_ok=True)
        return bucket_id

    def batch_bucket_files(self, *args: Any, **kwargs: Any) -> None:  # the local script's upload
        return None

    def sync_bucket(self, source: str, dest: str, **kwargs: Any) -> None:  # noqa: ARG002
        src, dst = (self._local(source), self._local(dest))
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)

    def _local(self, where: str) -> Path:
        return self.root / where.removeprefix("hf://buckets/") if where.startswith("hf://buckets/") else Path(where)

    def _upload_scripts_to_bucket(self, *, namespace: str, remote_to_local_file_names: dict[str, str], token: Any) -> list:  # noqa: ARG002
        from huggingface_hub import Volume

        return [Volume(type="bucket", source=f"{namespace}/jobs-artifacts", mount_path="/artifacts", path="s", read_only=False)]

    def list_jobs(self, *, namespace: str | None = None, **kwargs: Any):
        """The client asks the module-level `whoami` (the real service) for the namespace when none is given; here it asks the stand-in."""
        return super().list_jobs(namespace=namespace or self.whoami(token=kwargs.get("token"))["name"], **kwargs)
