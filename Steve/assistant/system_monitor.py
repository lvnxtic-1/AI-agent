"""
Steve AI Assistant – System Monitoring Module
==============================================
Monitors system resources: CPU, RAM, disk, battery, network, etc.
"""

import psutil
import platform
import subprocess
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from config import logger


class SystemMonitor:
    """System resource monitor for Windows."""

    @staticmethod
    def get_cpu() -> Dict[str, Any]:
        """Get CPU information and usage."""
        try:
            return {
                "usage_percent": psutil.cpu_percent(interval=0.5),
                "count": psutil.cpu_count(),
                "physical_count": psutil.cpu_count(logical=False),
                "frequency": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else {},
                "load_avg": psutil.getloadavg() if hasattr(psutil, "getloadavg") else [],
            }
        except Exception as e:
            logger.error(f"CPU monitoring error: {e}")
            return {"usage_percent": 0, "error": str(e)}

    @staticmethod
    def get_ram() -> Dict[str, Any]:
        """Get RAM usage information."""
        try:
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            return {
                "total": mem.total,
                "available": mem.available,
                "used": mem.used,
                "percent": mem.percent,
                "swap_total": swap.total,
                "swap_used": swap.used,
                "swap_percent": swap.percent,
            }
        except Exception as e:
            logger.error(f"RAM monitoring error: {e}")
            return {"percent": 0, "error": str(e)}

    @staticmethod
    def get_disk() -> Dict[str, Any]:
        """Get disk usage information."""
        try:
            disks = []
            for partition in psutil.disk_partitions():
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    disks.append({
                        "device": partition.device,
                        "mountpoint": partition.mountpoint,
                        "fstype": partition.fstype,
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "percent": usage.percent,
                    })
                except (PermissionError, OSError):
                    continue
            return {
                "disks": disks,
                "io_counters": psutil.disk_io_counters()._asdict() if psutil.disk_io_counters() else {},
            }
        except Exception as e:
            logger.error(f"Disk monitoring error: {e}")
            return {"disks": [], "error": str(e)}

    @staticmethod
    def get_battery() -> Dict[str, Any]:
        """Get battery information."""
        try:
            battery = psutil.sensors_battery()
            if battery:
                return {
                    "percent": battery.percent,
                    "charging": battery.power_plugged,
                    "remaining_seconds": battery.secsleft if battery.secsleft != -1 else None,
                    "remaining_time": str(datetime.fromtimestamp(battery.secsleft).strftime('%H:%M:%S'))
                    if battery.secsleft not in (-1, -2) else "Unknown",
                }
            return {"percent": None, "charging": None, "message": "No battery detected"}
        except Exception as e:
            logger.error(f"Battery monitoring error: {e}")
            return {"error": str(e)}

    @staticmethod
    def get_network() -> Dict[str, Any]:
        """Get network information."""
        try:
            net_io = psutil.net_io_counters()
            net_if = psutil.net_if_addrs()
            interfaces = {}
            for name, addrs in net_if.items():
                interfaces[name] = [
                    {"address": addr.address, "family": str(addr.family)}
                    for addr in addrs
                ]

            return {
                "bytes_sent": net_io.bytes_sent,
                "bytes_recv": net_io.bytes_recv,
                "packets_sent": net_io.packets_sent,
                "packets_recv": net_io.packets_recv,
                "interfaces": interfaces,
            }
        except Exception as e:
            logger.error(f"Network monitoring error: {e}")
            return {"error": str(e)}

    @staticmethod
    def get_wifi_status() -> Dict[str, Any]:
        """Get WiFi connection status and info."""
        try:
            if platform.system() == "Windows":
                # Use `netsh wlan` (fast, avoids slow Get-NetConnectionProfile calls)
                try:
                    result = subprocess.run(
                        ["netsh", "wlan", "show", "interfaces"],
                        capture_output=True, text=True, timeout=4,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    output = result.stdout or ""
                except (subprocess.TimeoutExpired, OSError):
                    output = ""

                ssid, signal = "No connection", "N/A"
                if output.strip():
                    # netsh prints one block per wireless interface; find a connected one.
                    for block in output.split("\n\n"):
                        if "state" in block.lower() and "connected" in block.lower():
                            for line in block.splitlines():
                                low = line.lower()
                                if "ssid" in low and ":" in line:
                                    ssid = line.split(":", 1)[1].strip() or "No connection"
                                elif "signal" in low and ":" in line:
                                    signal = line.split(":", 1)[1].strip() or "N/A"
                            break

                return {
                    "ssid": ssid,
                    "signal": signal,
                    "connected": bool(ssid and ssid != "No connection"),
                }
            return {"ssid": "N/A", "connected": False}
        except Exception as e:
            logger.error(f"WiFi status error: {e}")
            return {"error": str(e)}

    @staticmethod
    def get_uptime() -> Dict[str, Any]:
        """Get system uptime."""
        try:
            boot_time = psutil.boot_time()
            uptime_seconds = datetime.now().timestamp() - boot_time
            days = int(uptime_seconds // 86400)
            hours = int((uptime_seconds % 86400) // 3600)
            minutes = int((uptime_seconds % 3600) // 60)
            return {
                "boot_time": datetime.fromtimestamp(boot_time).isoformat(),
                "uptime_days": days,
                "uptime_hours": hours,
                "uptime_minutes": minutes,
                "uptime_string": f"{days}d {hours}h {minutes}m",
            }
        except Exception as e:
            logger.error(f"Uptime error: {e}")
            return {"error": str(e)}

    @staticmethod
    def get_process_list(top_n: int = 10) -> list:
        """Get top N processes by CPU usage."""
        try:
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    pinfo = proc.info
                    processes.append(pinfo)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            processes.sort(key=lambda x: x.get('cpu_percent', 0), reverse=True)
            return processes[:top_n]
        except Exception as e:
            logger.error(f"Process list error: {e}")
            return []

    @staticmethod
    def get_system_info() -> Dict[str, Any]:
        """Get comprehensive system information."""
        try:
            uname = platform.uname()
            return {
                "system": uname.system,
                "node_name": uname.node,
                "release": uname.release,
                "version": uname.version,
                "machine": uname.machine,
                "processor": uname.processor,
                "python_version": platform.python_version(),
                "cpu": SystemMonitor.get_cpu(),
                "ram": SystemMonitor.get_ram(),
                "disk": SystemMonitor.get_disk(),
                "battery": SystemMonitor.get_battery(),
                "network": SystemMonitor.get_network(),
                "uptime": SystemMonitor.get_uptime(),
            }
        except Exception as e:
            logger.error(f"System info error: {e}")
            return {"error": str(e)}

    @staticmethod
    def get_all_metrics() -> Dict[str, Any]:
        """Get all system metrics in one call."""
        return {
            "timestamp": datetime.now().isoformat(),
            "cpu": SystemMonitor.get_cpu(),
            "ram": SystemMonitor.get_ram(),
            "disk": SystemMonitor.get_disk(),
            "battery": SystemMonitor.get_battery(),
            "network": SystemMonitor.get_network(),
            "wifi": SystemMonitor.get_wifi_status(),
            "uptime": SystemMonitor.get_uptime(),
        }


# ─── Global System Monitor Instance ──────────────────────────────────────────
system_monitor = SystemMonitor()

