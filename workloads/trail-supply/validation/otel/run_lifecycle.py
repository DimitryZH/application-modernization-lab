"""Bounded integration regression for real Node services; never a soak verdict."""
if not __debug__:
    raise SystemExit("Optimized Python execution is unsupported: acceptance assertions must remain enabled.")

import hashlib
import json
import pathlib
import subprocess
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
WORKLOAD = HERE.parents[1]
FIXTURES = HERE / "lifecycle"
RUN = "trail-supply-lifecycle-" + uuid.uuid4().hex[:8]
OUT = HERE / "output" / RUN
SERVICES = {"currencyservice": 7000, "paymentservice": 50051}


def finalize_run(result, owned, network, command, inspect, save, output):
    """Finalize only this run's registered resources, even when diagnostics fail."""
    cleanup = []
    for name in reversed(owned):
        entry = {"name": name}
        try:
            save(name + "-before-cleanup.json", inspect(name))
        except Exception as error:
            entry.setdefault("diagnosticErrors", {})["inspect"] = str(error)
        try:
            logs = command(["docker", "logs", name], check=False)
            if logs.returncode:
                raise RuntimeError(f"docker logs exited {logs.returncode}")
            (output / (name + ".log")).write_text(logs.stdout, encoding="utf-8")
        except Exception as error:
            entry.setdefault("diagnosticErrors", {})["logs"] = str(error)
        try:
            removal = command(["docker", "rm", "-f", name], check=False)
            entry["removeExitCode"] = removal.returncode
        except Exception as error:
            entry["error"] = str(error)
        cleanup.append(entry)
    if network is not None:
        entry = {"network": network}
        try:
            removal = command(["docker", "network", "rm", network], check=False)
            entry["removeExitCode"] = removal.returncode
        except Exception as error:
            entry["error"] = str(error)
        cleanup.append(entry)
    result["cleanup"] = cleanup
    if any(x.get("removeExitCode", 1) != 0 or x.get("diagnosticErrors") for x in cleanup):
        result["status"] = "FAIL"
    save("summary.json", result)


def main():
    OUT.mkdir(parents=True)
    owned = []
    network_created = False
    result = {"status": "INCOMPLETE", "scope": "focused_lifecycle_regression", "services": {}}

    def save(name, value):
        (OUT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def command(args, timeout=60, check=True):
        proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout)
        with (OUT / "commands.log").open("a", encoding="utf-8") as log:
            log.write(json.dumps(args) + "\n" + proc.stdout + "\n")
        if check and proc.returncode:
            raise RuntimeError(f"Command failed ({proc.returncode}): {args[:3]}\n{proc.stdout[-3000:]}")
        return proc

    def inspect(name):
        return json.loads(command(["docker", "inspect", name]).stdout)[0]

    def launch(name, args):
        # Register before launch so even partial startup is cleaned up.
        owned.append(name)
        command(["docker", "run", "-d", "--name", name, "--label", "trail.lifecycle=" + RUN,
                 "--memory", "128m", "--memory-swap", "128m", "--cpus", "0.2",
                 "--pids-limit", "128", *args])

    def wait_file(path, timeout, containers, clients=()):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for name in containers:
                obj = inspect(name)
                if not obj["State"]["Running"] or obj["State"]["OOMKilled"] or obj["RestartCount"]:
                    raise RuntimeError(f"Unexpected container state: {name}: {obj['State']}")
            for name in clients:
                obj = inspect(name)
                if not obj["State"]["Running"] and obj["State"]["ExitCode"] != 0:
                    raise RuntimeError(f"Client exited abnormally: {name}: {obj['State']}")
            if path.exists():
                return
            time.sleep(.5)
        raise TimeoutError(f"Missing result: {path.name}")

    def wait_exit(name):
        code = command(["docker", "wait", name], timeout=15).stdout.strip()
        obj = inspect(name)
        assert code == "0" and obj["State"]["ExitCode"] == 0, (name, code, obj["State"])
        assert not obj["State"]["OOMKilled"] and obj["RestartCount"] == 0
        return obj

    try:
        assert command(["docker", "info", "--format", "{{.OSType}}"]).stdout.strip() == "linux"
        revision = command(["git", "rev-parse", "HEAD"]).stdout.strip()
        # Record actual source bytes separately from the base commit's label.
        inputs = {str(f.relative_to(WORKLOAD)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                  for service in SERVICES for f in (WORKLOAD / "src" / service).rglob("*")
                  if f.is_file() and "node_modules" not in f.parts}
        save("source.json", {"baseRevision": revision, "inputSha256": inputs,
                             "harnessSha256": {str(f.relative_to(HERE)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                                               for f in [pathlib.Path(__file__), *FIXTURES.iterdir()] if f.is_file()},
                             "gitStatus": command(["git", "status", "--short"]).stdout})
        images = {}
        for service in SERVICES:
            tag = RUN + "-" + service
            print("Building", service, flush=True)
            command(["docker", "build", "--platform", "linux/amd64", "--build-arg",
                     "SOURCE_REVISION=" + revision + "-lifecycle", "-t", tag,
                     str(WORKLOAD / "src" / service)], timeout=900)
            images[service] = command(["docker", "image", "inspect", tag, "--format", "{{.Id}}"]).stdout.strip()
            # Check both the pinned implementation support and the tested server bytes.
            support = command(["docker", "run", "--rm", "--network", "none", "--entrypoint", "node", images[service], "-e",
                "const fs=require('fs');const p=require('@grpc/grpc-js/package.json');"
                "if(p.version!=='1.14.1')throw Error('Review grpc-js version change');"
                "const s=fs.readFileSync(require.resolve('@grpc/grpc-js/build/src/server'),'utf8');"
                "if(!s.includes('grpc.max_connection_idle_ms'))throw Error('Idle option unsupported');"
                "console.log(JSON.stringify({grpc:p.version,idleOptionSupported:true}));"]).stdout
            save(service + "-support.json", json.loads(support))
            for filename in ["server.js", "telemetry.js", "package-lock.json"]:
                actual = command(["docker", "run", "--rm", "--network", "none", "--entrypoint", "sha256sum",
                                  images[service], "/usr/src/app/" + filename]).stdout.split()[0]
                assert actual == inputs[f"src/{service}/{filename}"], (service, filename)
            unit = command(["docker", "run", "--rm", "--network", "none", "--entrypoint", "npm", images[service], "test"])
            (OUT / (service + "-unit.log")).write_text(unit.stdout, encoding="utf-8")
            print("PASS", service, "existing telemetry tests", flush=True)
        probe_tag = RUN + "-health"
        command(["docker", "build", "--platform", "linux/amd64", "-f", str(FIXTURES / "Dockerfile.go"),
                 "-t", probe_tag, str(WORKLOAD)], timeout=900)
        probe = command(["docker", "image", "inspect", probe_tag, "--format", "{{.Id}}"]).stdout.strip()
        save("images.json", {**images, "healthClient": probe})
        command(["docker", "network", "create", "--internal", RUN])
        network_created = True
        for service, port in SERVICES.items():
            print("Checking", service, "connection lifecycle (bounded to 150 seconds)", flush=True)
            directory = OUT / service
            directory.mkdir()
            mount = ["--mount", f"type=bind,source={FIXTURES},target=/validation,readonly",
                     "--mount", f"type=bind,source={directory},target=/evidence"]
            name = RUN + "-" + service
            launch(name, ["--network", RUN, *mount, "-e", f"PORT={port}", "-e", "DISABLE_PROFILER=1",
                          "-e", "ONLINE_SHOP_TELEMETRY_ENABLED=true", "-e", "OTEL_SDK_DISABLED=false",
                          "-e", "OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:1",
                          "-e", "NODE_OPTIONS=--require=/validation/observer.cjs", images[service]])
            client = name + "-business"
            launch(client, ["--network", RUN, *mount, "--entrypoint", "node", images[service],
                            "/validation/client.cjs", f"{name}:{port}", service])
            wait_file(directory / "ready.json", 25, [name, client])
            health = name + "-health"
            launch(health, ["--network", RUN, "--mount", f"type=bind,source={directory},target=/evidence",
                            probe, f"{name}:{port}"])
            wait_file(directory / "client.json", 125, [name], [client, health])
            health_end = wait_exit(health)
            client_end = wait_exit(client)
            server_end = inspect(name)
            assert server_end["State"]["Running"] and not server_end["State"]["OOMKilled"] and server_end["RestartCount"] == 0
            outcome = json.loads((directory / "client.json").read_text())
            assert outcome["status"] == "PASS" and all(outcome["checks"].values())
            outcome["clientExitCodes"] = {"business": client_end["State"]["ExitCode"], "health": health_end["State"]["ExitCode"]}
            outcome["serverRunningBeforeCleanup"] = True
            outcome["serverOOMKilled"] = server_end["State"]["OOMKilled"]
            outcome["serverRestarts"] = server_end["RestartCount"]
            result["services"][service] = outcome
            print("PASS", service, json.dumps(outcome), flush=True)
        result["status"] = "PASS"
    except BaseException as error:
        result["status"] = "FAIL"
        result["error"] = str(error)
        raise
    finally:
        finalize_run(result, owned, RUN if network_created else None,
                     command, inspect, save, OUT)
        print("Result:", result["status"], OUT, flush=True)
    if result["status"] != "PASS":
        raise RuntimeError("Lifecycle validation or scoped cleanup failed")


if __name__ == "__main__":
    main()
