"""Keep Docker Desktop background analysis outside measured acceptance traffic."""
import json
import os
import subprocess
import time


def scout_processes():
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "ConvertTo-Json -InputObject @(Get-Process docker-scout -ErrorAction SilentlyContinue | "
         "Select-Object -ExpandProperty Id) -Compress"],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode:
        raise RuntimeError("Cannot inspect Docker Scout activity: " + result.stderr)
    return json.loads(result.stdout)


def wait_for_scout(output, timeout=600, read=None, monotonic=None, sleep=None):
    """Require two quiet samples; fail closed after a bounded wait, never disable Scout."""
    read = read or scout_processes
    monotonic = monotonic or time.monotonic
    sleep = sleep or time.sleep
    report = {"status": "INCOMPLETE", "timeoutSeconds": timeout, "samples": []}
    started = monotonic()
    quiet = 0
    try:
        if os.name != "nt" and read is scout_processes:
            report["status"] = "NOT_APPLICABLE"
            report["reason"] = "Windows Docker Desktop activity guard; no host settings changed"
            return
        while monotonic() - started < timeout:
            active = read()
            if not isinstance(active, list) or any(type(value) is not int or value <= 0 for value in active):
                raise ValueError("Invalid Docker Scout process observation")
            report["samples"].append({"elapsedSeconds": monotonic() - started,
                                      "scoutProcessIds": active})
            quiet = quiet + 1 if not active else 0
            if quiet == 2:
                report["status"] = "QUIET"
                return
            if active:
                print("Waiting for Docker Scout background analysis before acceptance", flush=True)
            sleep(5)
        raise TimeoutError("Docker Scout remained active; acceptance did not start")
    except BaseException as error:
        report["error"] = repr(error)
        raise
    finally:
        report["elapsedSeconds"] = monotonic() - started
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
