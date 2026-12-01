#!/usr/bin/env python3
"""Non-root, no-egress sandbox policy probe; imports Docling but never converts a document."""
from __future__ import annotations
import importlib.metadata
import json
import os
import socket
from pathlib import Path

def read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip()

def main() -> None:
    assert os.geteuid() != 0, "container is running as root"
    root_mount = next(
        (line.split() for line in Path("/proc/mounts").read_text(encoding="utf-8").splitlines()
         if len(line.split()) >= 4 and line.split()[1] == "/"),
        None,
    )
    assert root_mount is not None and "ro" in root_mount[3].split(","), "root filesystem mount is not read-only"
    root_read_only = True

    try:
        with Path("/input/synthetic-only.txt").open("a", encoding="utf-8") as stream:
            stream.write("must fail")
    except OSError:
        input_read_only = True
    else:
        raise AssertionError("input mount is writable")

    try:
        with socket.create_connection(("1.1.1.1", 53), timeout=2):
            raise AssertionError("outbound network unexpectedly reachable")
    except OSError:
        network_blocked = True

    output = Path("/output")
    output.mkdir(parents=True, exist_ok=True)
    (output / "probe-write-test.txt").write_text("ephemeral output only", encoding="utf-8")

    memory_max = int(read("/sys/fs/cgroup/memory.max"))
    pids_max = int(read("/sys/fs/cgroup/pids.max"))
    cpu_quota, cpu_period = read("/sys/fs/cgroup/cpu.max").split()
    cpu_limit = int(cpu_quota) / int(cpu_period)
    assert memory_max <= 2 * 1024 * 1024 * 1024, f"memory limit too high: {memory_max}"
    assert pids_max <= 128, f"PID limit too high: {pids_max}"
    assert cpu_limit <= 2.0, f"CPU limit too high: {cpu_limit}"

    from docling.document_converter import DocumentConverter  # noqa: F401
    docling_version = importlib.metadata.version("docling")
    result = {
        "format": "SACH_TROI_SANDBOX_PROBE_V1",
        "nonRoot": True,
        "rootFilesystemReadOnly": root_read_only,
        "inputMountReadOnly": input_read_only,
        "outputMountWritable": True,
        "outboundNetworkBlocked": network_blocked,
        "memoryLimitBytes": memory_max,
        "pidsLimit": pids_max,
        "cpuLimit": cpu_limit,
        "doclingImport": "PASS",
        "doclingVersion": docling_version,
        "documentConversionExecuted": False,
        "privateDataUsed": False,
    }
    (output / "probe.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
