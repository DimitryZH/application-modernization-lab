"""Persist shutdown diagnostics before enforcing the unchanged acceptance bound."""
import datetime
import json
import os
import subprocess
import time


def stop_application(compose, services, project, output, mode, already_stopped=()):
    output.mkdir(parents=True, exist_ok=True)
    report = {"mode": mode, "thresholdSeconds": 20, "diagnosticErrors": []}

    def host_snapshot(filename):
        try:
            if os.name == "nt":
                script = ("$cpu=Get-CimInstance Win32_Processor | Select-Object LoadPercentage; "
                          "$mem=Get-CimInstance Win32_OperatingSystem | "
                          "Select-Object FreePhysicalMemory,TotalVisibleMemorySize; "
                          "@{cpu=$cpu;memory=$mem} | ConvertTo-Json -Depth 4")
                result = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                                        capture_output=True, text=True, timeout=30)
                if result.returncode:
                    raise RuntimeError(result.stderr)
                value = json.loads(result.stdout)
            else:
                value = {"loadAverage": os.getloadavg()}
            (output / filename).write_text(json.dumps(value, indent=2), encoding="utf-8")
        except Exception as error:
            report["diagnosticErrors"].append(f"{filename}: {error}")

    def docker(filename, *args):
        try:
            result = subprocess.run(["docker", *args], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=30)
            (output / filename).write_text(result.stdout + result.stderr, encoding="utf-8")
            if result.returncode:
                raise RuntimeError(f"docker {args[0]} exited {result.returncode}")
            return result.stdout
        except Exception as error:
            report["diagnosticErrors"].append(f"{filename}: {error}")
            return ""

    since = str(int(time.time()))
    report["startedUtc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    host_snapshot("host-before.json")
    docker("resources-before.jsonl", "stats", "--no-stream", "--format", "{{json .}}")
    docker("engine-info.json", "info", "--format", "{{json .}}")
    started = time.monotonic()
    report["monotonicStart"] = started
    try:
        compose("stop", "-t", "15", *sorted(services))
    except BaseException as error:
        report["stopError"] = repr(error)
        raise
    finally:
        report["monotonicEnd"] = time.monotonic()
        report["seconds"] = report["monotonicEnd"] - started
        until = str(int(time.time()) + 1)
        ids = docker("container-ids.txt", "ps", "-aq", "--filter",
                     "label=com.docker.compose.project=" + project).split()
        try:
            states = json.loads(docker("containers.json", "inspect", *ids) or "[]") if ids else []
        except ValueError as error:
            report["diagnosticErrors"].append(f"containers.json: {error}")
            states = []
        report["services"] = {
            obj["Config"]["Labels"].get("com.docker.compose.service", obj["Name"]): {
                "state": obj["State"], "restartCount": obj["RestartCount"], "image": obj["Image"]
            } for obj in states
        }
        docker("events.jsonl", "events", "--since", since, "--until", until,
               "--filter", "label=com.docker.compose.project=" + project,
               "--format", "{{json .}}")
        for obj in states:
            docker(obj["Id"] + ".log", "logs", "--timestamps", obj["Id"])
        docker("resources-after.jsonl", "stats", "--no-stream", "--format", "{{json .}}")
        host_snapshot("host-after.json")
        (output / "shutdown.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    assert not report["diagnosticErrors"], report["diagnosticErrors"]
    assert report["seconds"] < 20, ("shutdown exceeded", mode, report["seconds"])
    for service in set(services) | set(already_stopped):
        entry = report["services"][service]
        state = entry["state"]
        assert not state["Running"] and state["ExitCode"] in (0, 143), (service, state)
        assert not state["OOMKilled"] and entry["restartCount"] == 0, (service, entry)
    return report
