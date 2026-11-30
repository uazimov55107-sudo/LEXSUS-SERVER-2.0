import platform
import time
import psutil
from datetime import datetime, timezone


_previous_net = psutil.net_io_counters()
_previous_time = time.monotonic()


def get_system_metrics():
    global _previous_net, _previous_time

    now = time.monotonic()
    elapsed = max(now - _previous_time, 0.001)

    current_net = psutil.net_io_counters()

    rx = max(0, current_net.bytes_recv - _previous_net.bytes_recv)
    tx = max(0, current_net.bytes_sent - _previous_net.bytes_sent)

    _previous_net = current_net
    _previous_time = now

    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hostname": platform.node(),
        "system": platform.system(),
        "platform": platform.release(),
        "architecture": platform.machine(),
        "cpu": {
            "cores": psutil.cpu_count(),
            "usage_percent": psutil.cpu_percent(interval=0.2)
        },
        "memory": {
            "total_gb": round(memory.total / 1024**3, 2),
            "used_gb": round(memory.used / 1024**3, 2),
            "free_gb": round(memory.available / 1024**3, 2),
            "usage_percent": memory.percent
        },
        "disk": {
            "total_gb": round(disk.total / 1024**3, 2),
            "free_gb": round(disk.free / 1024**3, 2),
            "usage_percent": disk.percent
        },
        "network": {
            "download_mbps": round(rx * 8 / elapsed / 1_000_000, 3),
            "upload_mbps": round(tx * 8 / elapsed / 1_000_000, 3),
            "received_mb": round(current_net.bytes_recv / 1024**2, 2),
            "sent_mb": round(current_net.bytes_sent / 1024**2, 2)
        },
        "uptime_seconds": int(time.time() - psutil.boot_time())
    }
