"""Run with Python 3.12 and curl. Use --docker only with an isolated test project."""
import json
import subprocess as sp
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

docker = "--docker" in sys.argv
base = "http://127.0.0.1:"
todo, links = base + "8000", base + "8001"
processes = []


def call(url, method="GET", data=None, status=200):
    args = ["curl", "-sS", "--max-time", "5", "-X", method, "-w",
            "\n%{http_code}\n%{redirect_url}", url]
    if data is not None:
        args += ["--json", json.dumps(data)]
    raw = sp.check_output(args, text=True, stderr=sp.PIPE)
    body, code, target = raw.rsplit("\n", 2)
    assert int(code) == status, (url, code, body)
    print(method, url, code, target, flush=True)
    if target:
        return target
    if url.endswith("/docs"):
        assert "swagger-ui" in body
    elif body:
        return json.loads(body)


def start(root):
    if docker:
        sp.run(["docker", "compose", "up", "-d"], check=True)
    else:
        import os
        for port, service in enumerate(["todo_app", "shorturl_app"], 8000):
            processes.append(sp.Popen(
                [sys.executable, "-m", "uvicorn", service + ".main:app",
                 "--port", str(port), "--log-level", "warning"],
                env={**os.environ, "DATA_DIR": str(Path(root) / service)}))
    for url in (todo, links):
        for _ in range(60):
            if any(p.poll() is not None for p in processes):
                raise RuntimeError("Server exited")
            try:
                call(url + "/docs")
                break
            except sp.CalledProcessError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Service unavailable")


def stop():
    if docker:
        sp.run(["docker", "compose", "down"], check=True)
    while processes:
        proc = processes.pop()
        proc.terminate()
        proc.wait(timeout=10)


with TemporaryDirectory() as root:
    try:
        start(root)
        item = call(todo + "/items", "POST", {"title": "Check release"}, 201)
        assert item["completed"] is False and item["description"] is None
        path = todo + "/items/" + str(item["id"])
        assert item in call(todo + "/items")
        assert call(path) == item
        update = {"title": "Ready", "description": "Reviewed", "completed": True}
        assert call(path, "PUT", update) == dict(update, id=item["id"])
        call(todo + "/items", "POST", {"title": "  "}, 422)
        dest = "https://example.org/course?q=api&part=2"
        link = call(links + "/shorten", "POST", {"url": dest}, 201)
        key = link["short_id"]
        stats = links + "/stats/" + key
        assert link["short_url"] == links + "/" + key
        assert call(stats)["clicks"] == 0
        assert call(link["short_url"], status=307) == dest
        call(links + "/shorten", "POST", {"url": "bad"}, 422)
        call(links + "/missing", status=404)
        call(links + "/stats/missing", status=404)
        stop()
        print("Restarting both services with the same storage", flush=True)
        start(root)
        assert call(path) == dict(update, id=item["id"])
        result = call(stats)
        assert result["full_url"] == dest and result["clicks"] == 1
        assert call(link["short_url"], status=307) == dest
        assert call(stats)["clicks"] == 2
        call(path, "DELETE", status=204)
        call(path, status=404)
        call(path, "PUT", update, 404)
        call(path, "DELETE", status=404)
        print("PASS: CRUD, redirects, validation, docs and persistence")
    finally:
        stop()
