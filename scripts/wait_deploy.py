"""Wait for this GitHub commit's Railway deployment, not an older successful one."""

import json
import os
import subprocess
import time


def main():
    deadline = time.monotonic() + 600
    expected = f"GitHub {os.environ['GITHUB_SHA']}"
    previous = None
    while time.monotonic() < deadline:
        result = subprocess.run(
            [
                "railway",
                "deployment",
                "list",
                "--service",
                "bot",
                "--environment",
                "production",
                "--limit",
                "5",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        rows = json.loads(result.stdout)
        current = next((r for r in rows if r.get("meta", {}).get("cliMessage") == expected), None)
        if current:
            status = current["status"]
            if status != previous:
                print(f"Deployment {current['id']}: {status}", flush=True)
                previous = status
            if status == "SUCCESS":
                return
            if status in {"FAILED", "CRASHED", "REMOVED", "SKIPPED"}:
                raise SystemExit(f"Deployment ended with {status}")
        time.sleep(10)
    raise SystemExit("Deployment status timed out; inspect Railway before retrying")


if __name__ == "__main__":
    main()
