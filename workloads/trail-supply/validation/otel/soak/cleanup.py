"""Cleanup only registered resources; diagnostic failures never skip removal."""


def cleanup_resources(owned, network, command, inspect, save, output):
    result = []
    for name in reversed(owned):
        entry = {"name": name}
        for phase, action in [
            ("before", lambda: save(output / (name + "-before-cleanup.json"), inspect(name))),
            ("stop", lambda: command(["docker", "stop", "--time", "15", name], False)),
            ("after", lambda: save(output / (name + "-stopped.json"), inspect(name))),
            ("remove", lambda: command(["docker", "rm", "-f", name], False)),
        ]:
            try:
                value = action()
                if phase in ("stop", "remove"):
                    entry[phase + "ExitCode"] = value.returncode
            except Exception as error:
                entry.setdefault("errors", {})[phase] = str(error)
        result.append(entry)
    if network:
        entry = {"network": network}
        try:
            entry["removeExitCode"] = command(["docker", "network", "rm", network], False).returncode
        except Exception as error:
            entry["errors"] = {"remove": str(error)}
        result.append(entry)
    return result
