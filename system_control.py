import os
import platform
import subprocess
from pathlib import Path

import psutil


WINDOWS_ROOT = Path(os.environ.get("SystemRoot", r"C:\Windows"))


def get_status() -> str:
    cpu = psutil.cpu_percent(interval=0.25)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(WINDOWS_ROOT.anchor if os.name == "nt" else "/")
    lines = [
        f"CPU: {cpu:.1f}%",
        f"RAM: {ram.percent:.1f}%",
        f"Dysk systemowy: {disk.percent:.1f}%",
    ]

    read_temperatures = getattr(psutil, "sensors_temperatures", None)
    if read_temperatures is not None:
        try:
            temperatures = read_temperatures()
        except OSError:
            temperatures = {}
        for name, entries in temperatures.items():
            for entry in entries:
                if entry.current is not None:
                    lines.append(f"{entry.label or name}: {entry.current:.1f} °C")
    if len(lines) == 3:
        lines.append("Temperatura: niedostępna")
    return "\n".join(lines)


def shutdown() -> None:
    system = platform.system()
    if system == "Windows":
        executable = WINDOWS_ROOT / "System32" / "shutdown.exe"
        command = [str(executable), "/s", "/t", "0"]
    elif system == "Linux":
        command = ["systemctl", "--no-ask-password", "poweroff"]
    else:
        raise RuntimeError("Wyłączanie obsługuje Windows i Linux z systemd.")

    subprocess.run(command, check=True, timeout=15, capture_output=True)
