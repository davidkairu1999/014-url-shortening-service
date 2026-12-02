"""Exercise an installed service over owned loopback HTTP using synthetic data."""

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def demonstrate(python: Path, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    qa = root / ".qa"
    qa.mkdir(exist_ok=True)
    lines = [
        "PROJECT 014 — ACTUAL INSTALLED SYNTHETIC HTTP DEMONSTRATION",
        "Loopback only. Redirects are inspected, never followed. Synthetic URLs only.",
        "UTC timestamps are actual observations, not benchmarks.",
        "",
    ]
    with tempfile.TemporaryDirectory(prefix="smoke-", dir=qa) as temporary:
        database = Path(temporary) / "links.sqlite3"
        subprocess.run(
            [
                str(python),
                "-I",
                "-m",
                "shortener",
                "init-db",
                "--database",
                str(database),
            ],
            cwd=root.parent,
            check=True,
            capture_output=True,
        )
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen(
            [
                str(python),
                "-I",
                "-m",
                "shortener",
                "serve",
                "--database",
                str(database),
                "--port",
                str(port),
            ],
            cwd=root.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirects()
        )

        def request(method, path, expected, payload=None, record=True):
            data = json.dumps(payload).encode() if payload is not None else None
            req = urllib.request.Request(
                base + path,
                data=data,
                method=method,
                headers={"Content-Type": "application/json"},
            )
            try:
                response = opener.open(req, timeout=2)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status, body = response.status, response.read(65536)
                location = response.headers.get("Location")
            assert status == expected, (method, path, status)
            result = (
                {"Location": location}
                if status == 302
                else json.loads(body)
                if body
                else None
            )
            if record:
                lines.extend(
                    [
                        f"{method} {path}"
                        + (" " + json.dumps(payload) if payload is not None else ""),
                        f"HTTP {status}",
                        json.dumps(result, ensure_ascii=False, sort_keys=True)
                        if result is not None
                        else "(empty body)",
                        "",
                    ]
                )
            return result

        try:
            deadline = time.monotonic() + 10
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Synthetic server exited before readiness.")
                try:
                    request("GET", "/health", 200, record=False)
                    break
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Synthetic server did not become ready."
                        ) from None
                    time.sleep(0.03)
            assert request("GET", "/health", 200) == {"status": "ok"}
            destination = "https://example.invalid/synthetic-guide?chapter=one"
            link = request("POST", "/links", 201, {"destination": destination})
            code = link["code"]
            assert link["destination"] == destination
            assert request("GET", f"/links/{code}", 200) == link
            assert request("GET", f"/links/{code}/stats", 200)["redirect_count"] == 0
            assert request("GET", f"/r/{code}", 302)["Location"] == destination
            assert request("GET", f"/r/{code}", 302)["Location"] == destination
            assert request("GET", f"/links/{code}/stats", 200)["redirect_count"] == 2
            request("POST", "/links", 422, {"destination": "javascript:alert(1)"})
            request(
                "POST", "/links", 422, {"destination": "https://name@example.invalid/"}
            )
            request("DELETE", f"/links/{code}", 204)
            request("GET", f"/links/{code}", 404)
            request("GET", f"/r/{code}", 404)
            request("GET", "/openapi.json", 200, record=False)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if process.stderr:
                process.stderr.close()
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        "PASS: installed loopback link creation, inspected redirects, atomic counts, "
        "validation, deletion and missing-link outcomes"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--output", type=Path, default=Path(".qa/demo.txt"))
    args = parser.parse_args()
    demonstrate(args.python.absolute(), args.output.absolute())
