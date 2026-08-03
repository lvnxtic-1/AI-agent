"""
Steve AI Assistant – Desktop Automation Module
===============================================
Controls Windows desktop: open apps, folders, websites, search,
file operations, screenshots, clipboard, and system commands.
"""

import os
import subprocess
import webbrowser
import pyautogui
import pyperclip
import logging
from pathlib import Path
from typing import Optional, List, Tuple
from datetime import datetime

from config import settings, logger, PATHS
from assistant.database import db


class Automation:
    """Desktop automation controller for Windows."""

    def __init__(self):
        self._screenshot_dir = PATHS["data"] / "screenshots"
        self._screenshot_dir.mkdir(parents=True, exist_ok=True)

        # Configure pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.5

    # ─── Application Launchers ───────────────────────────────────────────

    def open_application(self, app_name: str) -> bool:
        """Open a Windows application by name."""
        app_map = {
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
            "explorer": "explorer.exe",
            "task manager": "taskmgr.exe",
            "control panel": "control.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "powershell": "powershell.exe",
            "terminal": "wt.exe" if self._is_windows_terminal_available() else "cmd.exe",
            "chrome": self._get_chrome_path(),
            "edge": "msedge.exe",
            "firefox": "firefox.exe",
            "vscode": "code.exe",
            "code": "code.exe",
            "settings": "ms-settings:",
            "snipping tool": "SnippingTool.exe",
        }

        executable = app_map.get(app_name.lower(), app_name)
        try:
            if executable.endswith(":"):  # URI scheme like ms-settings:
                os.system(f"start {executable}")
            else:
                subprocess.Popen(executable, shell=True)
            logger.info(f"Opened application: {app_name}")
            db.log_automation("open_app", app_name, "success")
            return True
        except FileNotFoundError:
            logger.warning(f"Application not found: {app_name}")
            db.log_automation("open_app", app_name, "failed", "not found")
            return False
        except Exception as e:
            logger.error(f"Failed to open {app_name}: {e}")
            db.log_automation("open_app", app_name, "failed", str(e))
            return False

    def open_folder(self, folder_path: str) -> bool:
        """Open a folder in File Explorer."""
        try:
            resolved = Path(folder_path).resolve()
            if resolved.exists() and resolved.is_dir():
                os.startfile(str(resolved))
                logger.info(f"Opened folder: {resolved}")
                return True
            else:
                logger.warning(f"Folder not found: {folder_path}")
                return False
        except Exception as e:
            logger.error(f"Failed to open folder: {e}")
            return False

    def open_website(self, url: str) -> bool:
        """Open a website in the default browser."""
        try:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            webbrowser.open(url)
            logger.info(f"Opened website: {url}")
            db.log_automation("open_website", url, "success")
            return True
        except Exception as e:
            logger.error(f"Failed to open website: {e}")
            return False

    def search_google(self, query: str) -> bool:
        """Search Google for a query."""
        return self.open_website(f"https://www.google.com/search?q={query.replace(' ', '+')}")

    def search_youtube(self, query: str) -> bool:
        """Search YouTube for a query."""
        return self.open_website(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")

    def search_files(self, query: str) -> List[Path]:
        """Search for files on the system."""
        results = []
        search_paths = [
            Path.home() / "Desktop",
            Path.home() / "Documents",
            Path.home() / "Downloads",
        ]
        try:
            for search_path in search_paths:
                if search_path.exists():
                    for file in search_path.rglob(f"*{query}*"):
                        if file.is_file():
                            results.append(file)
                            if len(results) >= 20:  # Limit results
                                break
            logger.info(f"Found {len(results)} files matching '{query}'")
            return results
        except Exception as e:
            logger.error(f"File search error: {e}")
            return []

    # ─── Screenshot ──────────────────────────────────────────────────────

    def take_screenshot(self, filename: Optional[str] = None) -> Optional[Path]:
        """Capture a screenshot."""
        try:
            if not filename:
                filename = f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            filepath = self._screenshot_dir / filename
            screenshot = pyautogui.screenshot()
            screenshot.save(str(filepath))
            logger.info(f"Screenshot saved: {filepath}")
            db.log_automation("screenshot", str(filepath), "success")
            return filepath
        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            return None

    # ─── Clipboard ───────────────────────────────────────────────────────

    def copy_to_clipboard(self, text: str) -> bool:
        """Copy text to clipboard."""
        try:
            pyperclip.copy(text)
            logger.debug("Text copied to clipboard")
            return True
        except Exception as e:
            logger.error(f"Clipboard copy failed: {e}")
            return False

    def paste_from_clipboard(self) -> Optional[str]:
        """Get text from clipboard."""
        try:
            return pyperclip.paste()
        except Exception as e:
            logger.error(f"Clipboard paste failed: {e}")
            return None

    def clear_clipboard(self) -> None:
        """Clear the clipboard."""
        try:
            pyperclip.copy("")
            logger.debug("Clipboard cleared")
        except Exception as e:
            logger.error(f"Failed to clear clipboard: {e}")

    # ─── Keyboard & Mouse ───────────────────────────────────────────────

    def type_text(self, text: str, interval: float = 0.05) -> bool:
        """Type text using keyboard simulation."""
        try:
            pyautogui.write(text, interval=interval)
            logger.debug(f"Typed text ({len(text)} chars)")
            return True
        except Exception as e:
            logger.error(f"Type text failed: {e}")
            return False

    def press_key(self, key: str) -> bool:
        """Press a keyboard key."""
        try:
            pyautogui.press(key)
            logger.debug(f"Pressed key: {key}")
            return True
        except Exception as e:
            logger.error(f"Key press failed: {e}")
            return False

    def hotkey(self, *keys: str) -> bool:
        """Execute a hotkey combination."""
        try:
            pyautogui.hotkey(*keys)
            logger.debug(f"Hotkey: {'+'.join(keys)}")
            return True
        except Exception as e:
            logger.error(f"Hotkey failed: {e}")
            return False

    def move_mouse(self, x: int, y: int) -> bool:
        """Move mouse to coordinates."""
        try:
            pyautogui.moveTo(x, y)
            return True
        except Exception as e:
            logger.error(f"Mouse move failed: {e}")
            return False

    def click(self, x: Optional[int] = None, y: Optional[int] = None,
              button: str = "left") -> bool:
        """Click at current or specified position."""
        try:
            if x is not None and y is not None:
                pyautogui.click(x, y, button=button)
            else:
                pyautogui.click(button=button)
            return True
        except Exception as e:
            logger.error(f"Click failed: {e}")
            return False

    # ─── System Commands ─────────────────────────────────────────────────

    def lock_screen(self) -> bool:
        """Lock the Windows workstation."""
        try:
            subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True)
            logger.info("Workstation locked")
            return True
        except Exception as e:
            logger.error(f"Lock screen failed: {e}")
            return False

    def shutdown(self, delay: int = 60) -> bool:
        """Shutdown the computer with delay."""
        try:
            subprocess.run(f"shutdown /s /t {delay}", shell=True)
            logger.info(f"Shutdown scheduled in {delay} seconds")
            return True
        except Exception as e:
            logger.error(f"Shutdown failed: {e}")
            return False

    def restart(self, delay: int = 60) -> bool:
        """Restart the computer with delay."""
        try:
            subprocess.run(f"shutdown /r /t {delay}", shell=True)
            logger.info(f"Restart scheduled in {delay} seconds")
            return True
        except Exception as e:
            logger.error(f"Restart failed: {e}")
            return False

    def cancel_shutdown(self) -> bool:
        """Cancel scheduled shutdown."""
        try:
            subprocess.run("shutdown /a", shell=True)
            logger.info("Shutdown cancelled")
            return True
        except Exception as e:
            logger.error(f"Cancel shutdown failed: {e}")
            return False

    def sleep(self) -> bool:
        """Put computer to sleep."""
        try:
            subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
            logger.info("Computer going to sleep")
            return True
        except Exception as e:
            logger.error(f"Sleep failed: {e}")
            return False

    def open_task_manager(self) -> bool:
        """Open Windows Task Manager."""
        try:
            subprocess.Popen("taskmgr.exe")
            return True
        except Exception:
            return self.open_application("task manager")

    # ─── Volume Control ──────────────────────────────────────────────────

    def set_volume(self, level: int) -> bool:
        """Set system volume (0-100)."""
        try:
            level = max(0, min(100, level))
            # Using PowerShell to set volume
            cmd = f'(New-Object -ComObject WScript.Shell).SendKeys([char]173)' if level == 0 else \
                  f"""
                  $obj = New-Object -ComObject WScript.Shell;
                  for($i=0; $i -lt 50; $i++) {{ $obj.SendKeys([char]175) }};
                  for($i=0; $i -lt {50 - level//2}; $i++) {{ $obj.SendKeys([char]174) }};
                  """
            subprocess.run(["powershell", "-Command", cmd], capture_output=True)
            logger.info(f"Volume set to {level}%")
            return True
        except Exception as e:
            logger.error(f"Volume control failed: {e}")
            return False

    def mute(self) -> bool:
        """Mute/unmute system audio."""
        try:
            cmd = '(New-Object -ComObject WScript.Shell).SendKeys([char]173)'
            subprocess.run(["powershell", "-Command", cmd], capture_output=True)
            logger.info("Audio toggled mute")
            return True
        except Exception as e:
            logger.error(f"Mute failed: {e}")
            return False

    # ─── Helpers ─────────────────────────────────────────────────────────

    def _get_chrome_path(self) -> str:
        """Find Chrome executable path."""
        common_paths = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for path in common_paths:
            if os.path.isfile(path):
                return path
        return "chrome.exe"

    def _is_windows_terminal_available(self) -> bool:
        """Check if Windows Terminal is installed."""
        wt_paths = [
            os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe"),
            os.path.expandvars(r"%ProgramFiles%\WindowsApps\wt.exe"),
        ]
        return any(os.path.isfile(p) for p in wt_paths)

    def get_mouse_position(self) -> Tuple[int, int]:
        """Get current mouse cursor position."""
        return pyautogui.position()

    def get_screen_size(self) -> Tuple[int, int]:
        """Get screen resolution."""
        return pyautogui.size()


# ─── Global Automation Instance ───────────────────────────────────────────────
automation = Automation()

