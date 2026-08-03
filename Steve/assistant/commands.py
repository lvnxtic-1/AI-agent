"""
Steve AI Assistant – Command Processor
=======================================
Parses user input, identifies intent, and dispatches to appropriate handlers.
This is the central routing hub for all user commands.
"""

import re
import json
import logging
from pathlib import Path
from typing import Optional, Callable, Dict, Any, List, Tuple
from enum import Enum
from datetime import datetime

from config import settings, logger
from assistant.database import db
from assistant.automation import automation
from assistant.system_monitor import system_monitor
from assistant.ai import ai_engine
from assistant.speech import speech_engine
from assistant.memory import memory_manager


class Intent(Enum):
    """Recognized user intents."""
    # General
    GREETING = "greeting"
    FAREWELL = "farewell"
    THANKS = "thanks"
    HELP = "help"
    STATUS = "status"

    # System
    SYSTEM_INFO = "system_info"
    CPU_INFO = "cpu_info"
    RAM_INFO = "ram_info"
    DISK_INFO = "disk_info"
    BATTERY_INFO = "battery_info"
    NETWORK_INFO = "network_info"
    UPTIME = "uptime"

    # Automation
    OPEN_APP = "open_app"
    OPEN_FOLDER = "open_folder"
    OPEN_WEBSITE = "open_website"
    SEARCH_GOOGLE = "search_google"
    SEARCH_YOUTUBE = "search_youtube"
    SEARCH_FILES = "search_files"
    SCREENSHOT = "screenshot"
    LOCK_SCREEN = "lock_screen"
    SHUTDOWN = "shutdown"
    RESTART = "restart"
    VOLUME_SET = "volume_set"
    MUTE = "mute"

    # Productivity
    ADD_NOTE = "add_note"
    GET_NOTES = "get_notes"
    DELETE_NOTE = "delete_note"
    ADD_TODO = "add_todo"
    GET_TODOS = "get_todos"
    TOGGLE_TODO = "toggle_todo"
    SET_REMINDER = "set_reminder"
    SET_ALARM = "set_alarm"
    CALCULATE = "calculate"
    WEATHER = "weather"
    NEWS = "news"

    # AI / Code
    ASK_AI = "ask_ai"
    EXPLAIN_CODE = "explain_code"
    GENERATE_CODE = "generate_code"
    DEBUG_CODE = "debug_code"
    SUMMARIZE = "summarize"

    # Developer
    GIT_HELP = "git_help"
    GITHUB_HELP = "github_help"
    PYTHON_HELP = "python_help"
    SQL_HELP = "sql_help"
    DOCKER_HELP = "docker_help"

    # Memory
    SAVE_MEMORY = "save_memory"
    GET_MEMORY = "get_memory"
    CLEAR_MEMORY = "clear_memory"

    # Unknown
    UNKNOWN = "unknown"


class CommandProcessor:
    """Parses user input and dispatches to the appropriate handler."""

    def __init__(self):
        self._handlers: Dict[Intent, Callable] = self._register_handlers()
        self._patterns = self._compile_patterns()

    def _register_handlers(self) -> Dict[Intent, Callable]:
        """Register intent handlers."""
        return {
            # General
            Intent.GREETING: self._handle_greeting,
            Intent.FAREWELL: self._handle_farewell,
            Intent.THANKS: self._handle_thanks,
            Intent.HELP: self._handle_help,
            Intent.STATUS: self._handle_status,

            # System
            Intent.SYSTEM_INFO: self._handle_system_info,
            Intent.CPU_INFO: self._handle_cpu_info,
            Intent.RAM_INFO: self._handle_ram_info,
            Intent.DISK_INFO: self._handle_disk_info,
            Intent.BATTERY_INFO: self._handle_battery_info,
            Intent.NETWORK_INFO: self._handle_network_info,
            Intent.UPTIME: self._handle_uptime,

            # Automation
            Intent.OPEN_APP: self._handle_open_app,
            Intent.OPEN_FOLDER: self._handle_open_folder,
            Intent.OPEN_WEBSITE: self._handle_open_website,
            Intent.SEARCH_GOOGLE: self._handle_search_google,
            Intent.SEARCH_YOUTUBE: self._handle_search_youtube,
            Intent.SEARCH_FILES: self._handle_search_files,
            Intent.SCREENSHOT: self._handle_screenshot,
            Intent.LOCK_SCREEN: self._handle_lock_screen,
            Intent.SHUTDOWN: self._handle_shutdown,
            Intent.RESTART: self._handle_restart,
            Intent.VOLUME_SET: self._handle_volume_set,
            Intent.MUTE: self._handle_mute,

            # Productivity
            Intent.ADD_NOTE: self._handle_add_note,
            Intent.GET_NOTES: self._handle_get_notes,
            Intent.DELETE_NOTE: self._handle_delete_note,
            Intent.ADD_TODO: self._handle_add_todo,
            Intent.GET_TODOS: self._handle_get_todos,
            Intent.TOGGLE_TODO: self._handle_toggle_todo,
            Intent.SET_REMINDER: self._handle_set_reminder,
            Intent.SET_ALARM: self._handle_set_alarm,
            Intent.CALCULATE: self._handle_calculate,
            Intent.WEATHER: self._handle_weather,
            Intent.NEWS: self._handle_news,

            # AI / Code
            Intent.ASK_AI: self._handle_ask_ai,
            Intent.EXPLAIN_CODE: self._handle_explain_code,
            Intent.GENERATE_CODE: self._handle_generate_code,
            Intent.DEBUG_CODE: self._handle_debug_code,
            Intent.SUMMARIZE: self._handle_summarize,

            # Developer
            Intent.GIT_HELP: self._handle_git_help,
            Intent.PYTHON_HELP: self._handle_python_help,
            Intent.SQL_HELP: self._handle_sql_help,
            Intent.DOCKER_HELP: self._handle_docker_help,

            # Memory
            Intent.SAVE_MEMORY: self._handle_save_memory,
            Intent.GET_MEMORY: self._handle_get_memory,
            Intent.CLEAR_MEMORY: self._handle_clear_memory,
        }

    def _compile_patterns(self) -> Dict[Intent, List[str]]:
        """Compile regex patterns for intent matching."""
        return {
            # Greetings
            Intent.GREETING: [
                r"\b(?:hey|hello|hi|good morning|good afternoon|good evening)\b",
                r"\bwhat'?s up\b", r"\bhow are you\b",
            ],
            Intent.FAREWELL: [
                r"\b(?:bye|goodbye|see you|good night|exit|quit)\b",
            ],
            Intent.THANKS: [
                r"\b(?:thanks|thank you|appreciate it)\b",
            ],
            Intent.HELP: [
                r"\b(?:help|what can you do|capabilities|commands)\b",
            ],

            # System
            Intent.SYSTEM_INFO: [
                r"\b(?:system info|computer info|specs|system information)\b",
            ],
            Intent.CPU_INFO: [
                r"\b(?:cpu|processor|cpu usage)\b",
            ],
            Intent.RAM_INFO: [
                r"\b(?:ram|memory|memory usage)\b",
            ],
            Intent.DISK_INFO: [
                r"\b(?:disk|storage|drive|hard drive|space)\b",
            ],
            Intent.BATTERY_INFO: [
                r"\b(?:battery|power|charge level)\b",
            ],
            Intent.NETWORK_INFO: [
                r"\b(?:network|internet|wifi|connection|ip)\b",
            ],
            Intent.UPTIME: [
                r"\b(?:uptime|up\s?time)\b",
                r"\bhow long\b.*\b(?:computer|system|pc)\b.*\brunning\b",
            ],

            # Status is checked after system intents so that phrases like
            # "battery status" / "wifi status" route to specific monitors first.
            Intent.STATUS: [
                r"\b(?:status|how are you|are you there)\b",
                r"\bwhat'?s your status\b",
            ],

            # Automation
            # NOTE: OPEN_FOLDER / OPEN_WEBSITE / SEARCH_YOUTUBE must be checked
            # BEFORE the greedy OPEN_APP / SEARCH_GOOGLE patterns so that
            # specific commands route to the correct handler.
            Intent.OPEN_FOLDER: [
                r"\bopen\s+folder\s+(.+)\b",
                r"\bshow\s+folder\s+(.+)\b",
                r"\bopen\s+directory\s+(.+)\b",
            ],
            Intent.OPEN_WEBSITE: [
                r"\b(?:go to|open|visit|navigate to)\s+website\s+(?:https?://)?([^\s]+)\b",
                r"\b(?:go to|open|visit|navigate to)\s+(?:https?://)?(?:www\.)?([a-z0-9-]+\.\w{2,}(?:[/?#]\S*)?)\b",
            ],
            Intent.OPEN_APP: [
                r"\bopen\s+(.+)\b",
                r"\blaunch\s+(.+)\b",
                r"\bstart\s+(.+)\b",
            ],
            Intent.SEARCH_YOUTUBE: [
                r"\b(?:search|find)\s+(?:on\s+)?youtube\s+(?:for\s+)?(.+)\b",
                r"\byoutube\s+(?:search\s+)?(.+)\b",
            ],
            Intent.SEARCH_GOOGLE: [
                r"\b(?:search|google|look up)\s+(?:for\s+)?(.+)\b",
                r"\bsearch\s+google\s+(?:for\s+)?(.+)\b",
            ],
            Intent.SEARCH_FILES: [
                r"\b(?:search|find)\s+(?:for\s+)?files?\s+(?:named\s+|called\s+)?(.+)\b",
                r"\bfind\s+file\s+(.+)\b",
            ],
            Intent.SCREENSHOT: [
                r"\b(?:take|capture)\s+(?:a\s+)?screenshot\b",
                r"\bscreenshot\b",
            ],
            Intent.LOCK_SCREEN: [
                r"\block\s+(?:the\s+)?(?:computer|screen|workstation|pc)\b",
            ],
            Intent.SHUTDOWN: [
                r"\bshut\s*(?:down|off)\s+(?:the\s+)?(?:computer|system|pc)\b",
                r"\bturn\s+off\s+(?:the\s+)?(?:computer|pc)\b",
                r"\bshutdown\b",
            ],
            Intent.RESTART: [
                r"\brestart\s+(?:the\s+)?(?:computer|system|pc)\b",
                r"\breboot\b",
                r"\brestart\b",
            ],
            Intent.VOLUME_SET: [
                r"\bset\s+volume\s+to\s+(\d+)\b",
                r"\bvolume\s+(\d+)\b",
                r"\bturn\s+(?:up|down)\s+volume\b",
            ],
            Intent.MUTE: [
                r"\bmute\b",
                r"\bunmute\b",
                r"\bsilence\b",
            ],

            # Productivity
            Intent.ADD_NOTE: [
                r"\b(?:create|add|make|take)\s+(?:a\s+)?note\s+(?:called\s+|named\s+)?(.+)\b",
                r"\bnote\s+(?:down\s+)?(.+)\b",
            ],
            Intent.GET_NOTES: [
                r"\b(?:show|get|list|find)\s+(?:my\s+)?notes\b",
                r"\bwhat are my notes\b",
            ],
            Intent.DELETE_NOTE: [
                r"\bdelete\s+(?:note\s+)?(.+)\b",
                r"\bremove\s+note\s+(.+)\b",
            ],
            Intent.ADD_TODO: [
                r"\b(?:add|create|make)\s+(?:a\s+)?(?:todo|task)\s+(?:to\s+)?(.+)\b",
            ],
            Intent.GET_TODOS: [
                r"\b(?:show|list|get)\s+(?:my\s+)?(?:todos|tasks)\b",
                r"\bwhat are my (?:todos|tasks)\b",
            ],
            Intent.TOGGLE_TODO: [
                r"\b(?:complete|done|finish|mark)\s+(?:todo|task)\s+(.+)\b",
            ],
            Intent.SET_REMINDER: [
                r"\b(?:set|create|add)\s+(?:a\s+)?reminder\s+(?:to\s+|for\s+)?(.+?)(?:\s+at\s+|\s+in\s+)(.+)\b",
            ],
            Intent.SET_ALARM: [
                r"\b(?:set|create)\s+(?:an?\s+)?alarm\s+(?:for\s+|at\s+)?(.+)\b",
                r"\balarm\s+(.+)\b",
            ],

            # AI / Code
            # NOTE: ASK_AI is checked before CALCULATE so that phrases like
            # "ask what is python" route to the AI, not the calculator.
            Intent.ASK_AI: [
                r"\b(?:ask|question|query)\s+(.+)\b",
                r"\b(?:tell me|explain)\s+(.+)\b",
            ],
            Intent.CALCULATE: [
                r"\b(?:calculate|compute)\s+(.+)\b",
                r"\b(?:math|calc)\s+(.+)\b",
                r"\bwhat is\s+([\d+\-*/().\s]+)\b",
            ],
            Intent.WEATHER: [
                r"\b(?:weather|temperature|forecast)\b",
                r"\bwhat'?s the weather\b",
            ],
            Intent.NEWS: [
                r"\b(?:news|headlines|latest news)\b",
                r"\bwhat'?s in the news\b",
            ],

            Intent.EXPLAIN_CODE: [
                r"\bexplain\s+(?:this\s+)?code\b",
                r"\bwhat does this code do\b",
            ],
            Intent.GENERATE_CODE: [
                r"\b(?:generate|write|create)\s+(?:code|script|program|function)\s+(?:for|to|that)\s+(.+)\b",
                r"\bcode\s+(.+)\b",
            ],
            Intent.DEBUG_CODE: [
                r"\bdebug\s+(?:this\s+)?(?:code|error|issue)\b",
                r"\bfix\s+(?:this\s+)?(?:code|error|bug)\b",
            ],
            Intent.SUMMARIZE: [
                r"\bsummarize\s+(.+)\b",
                r"\bsummary\s+(?:of\s+)?(.+)\b",
            ],

            # Developer
            Intent.GIT_HELP: [
                r"\bgit\s+(.+)\b",
                r"\b(?:git\s+)?(?:commit|push|pull|branch|merge)\b",
            ],
            Intent.PYTHON_HELP: [
                r"\bpython\s+(.+)\b",
                r"\bpip\s+(.+)\b",
            ],
            Intent.SQL_HELP: [
                r"\bsql\s+(.+)\b",
                r"\b(?:query|database)\s+(.+)\b",
            ],
            Intent.DOCKER_HELP: [
                r"\bdocker\s+(.+)\b",
                r"\bcontainer\s+(.+)\b",
            ],

            # Memory
            Intent.SAVE_MEMORY: [
                r"\b(?:remember|save|store)\s+(?:that|this)\s+(.+)\b",
            ],
            Intent.GET_MEMORY: [
                r"\b(?:what do you remember|recall|remember)\s+(?:about\s+)?(.+)\b",
                r"\bdo you remember\s+(.+)\b",
            ],
            Intent.CLEAR_MEMORY: [
                r"\b(?:clear|forget|erase|delete)\s+(?:your\s+)?(?:memory|memories)\b",
            ],
        }

    def parse(self, text: str) -> Tuple[Intent, Dict[str, Any]]:
        """Parse user input and extract intent and parameters."""
        if not text:
            return Intent.UNKNOWN, {}

        text_lower = text.lower().strip()

        # Try to match patterns
        for intent, patterns in self._patterns.items():
            for pattern in patterns:
                match = re.search(pattern, text_lower)
                if match:
                    groups = match.groups()
                    params = {"matched_text": match.group(0)}

                    if groups:
                        params["query"] = groups[0].strip()

                    # Extract additional context
                    if intent == Intent.OPEN_APP:
                        params["app_name"] = groups[0].strip() if groups else text
                    elif intent == Intent.OPEN_WEBSITE:
                        params["url"] = groups[0].strip() if groups else text
                    elif intent == Intent.SEARCH_GOOGLE:
                        params["query"] = groups[0].strip() if groups else text
                    elif intent == Intent.VOLUME_SET:
                        if groups:
                            try:
                                params["level"] = int(groups[0])
                            except ValueError:
                                params["level"] = 50

                    logger.debug(f"Parsed intent: {intent.value}, params: {params}")
                    return intent, params

        # Fallback to AI for unknown intents
        return Intent.ASK_AI, {"query": text}

    def execute(self, text: str) -> str:
        """Parse text and execute the command, returning a response."""
        intent, params = self.parse(text)
        handler = self._handlers.get(intent)

        if handler:
            try:
                return handler(params)
            except Exception as e:
                logger.error(f"Command execution error: {e}")
                return f"Sorry, I encountered an error: {str(e)}"
        else:
            return self._handle_ask_ai({"query": text})

    # ─── Handler Implementations ─────────────────────────────────────────

    def _handle_greeting(self, params: Dict) -> str:
        hour = datetime.now().hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        return f"{greeting}! I'm Steve, your AI assistant. How can I help you today?"

    def _handle_farewell(self, params: Dict) -> str:
        return "Goodbye! I'll be here if you need me. Have a great day!"

    def _handle_thanks(self, params: Dict) -> str:
        return "You're welcome! Happy to help. Let me know if you need anything else."

    def _handle_help(self, params: Dict) -> str:
        return """I can help you with:
📱 **Apps** - Open applications, folders, websites
🔍 **Search** - Google, YouTube, file search
🖥️ **System** - CPU, RAM, disk, battery, network stats
📝 **Productivity** - Notes, todos, reminders, alarms
🤖 **AI** - Answer questions, explain/generate/debug code
📸 **Screenshots** - Capture your screen
⚙️ **Settings** - Volume, lock screen, shutdown
Just tell me what you need!"""

    def _handle_status(self, params: Dict) -> str:
        metrics = system_monitor.get_all_metrics()
        cpu = metrics.get("cpu", {}).get("usage_percent", 0)
        ram = metrics.get("ram", {}).get("percent", 0)
        return f"I'm online and ready! CPU: {cpu}% | RAM: {ram}% | How can I assist?"

    def _handle_system_info(self, params: Dict) -> str:
        info = system_monitor.get_system_info()
        cpu = info.get("cpu", {})
        ram = info.get("ram", {})
        return (
            f"System: {info.get('system', 'N/A')} {info.get('release', 'N/A')}\n"
            f"CPU: {cpu.get('count', 0)} cores at {cpu.get('frequency', {}).get('current', 0):.0f}MHz\n"
            f"RAM: {ram.get('used', 0) / (1024**3):.1f}/{ram.get('total', 0) / (1024**3):.1f} GB used\n"
            f"Uptime: {info.get('uptime', {}).get('uptime_string', 'N/A')}"
        )

    def _handle_cpu_info(self, params: Dict) -> str:
        cpu = system_monitor.get_cpu()
        return (
            f"CPU Usage: {cpu.get('usage_percent', 0)}%\n"
            f"Cores: {cpu.get('count', 0)} physical, {cpu.get('physical_count', 0)} logical\n"
            f"Frequency: {cpu.get('frequency', {}).get('current', 0):.0f} MHz"
        )

    def _handle_ram_info(self, params: Dict) -> str:
        ram = system_monitor.get_ram()
        total_gb = ram.get('total', 0) / (1024**3)
        used_gb = ram.get('used', 0) / (1024**3)
        return (
            f"RAM Usage: {ram.get('percent', 0)}%\n"
            f"Used: {used_gb:.1f} GB / Total: {total_gb:.1f} GB\n"
            f"Available: {ram.get('available', 0) / (1024**3):.1f} GB"
        )

    def _handle_disk_info(self, params: Dict) -> str:
        disk = system_monitor.get_disk()
        disks_info = []
        for d in disk.get("disks", []):
            disks_info.append(
                f"{d['device']}: {d['used'] / (1024**3):.1f}/{d['total'] / (1024**3):.1f} GB ({d['percent']}%)"
            )
        return "\n".join(disks_info) if disks_info else "No disk information available."

    def _handle_battery_info(self, params: Dict) -> str:
        battery = system_monitor.get_battery()
        if battery.get("percent") is not None:
            status = "charging" if battery.get("charging") else "discharging"
            return (
                f"Battery: {battery['percent']}% ({status})\n"
                f"Remaining: {battery.get('remaining_time', 'Unknown')}"
            )
        return battery.get("message", "No battery information available.")

    def _handle_network_info(self, params: Dict) -> str:
        net = system_monitor.get_network()
        wifi = system_monitor.get_wifi_status()
        sent_mb = net.get('bytes_sent', 0) / (1024**2)
        recv_mb = net.get('bytes_recv', 0) / (1024**2)
        return (
            f"WiFi: {wifi.get('ssid', 'N/A')} (Signal: {wifi.get('signal', 'N/A')})\n"
            f"Data: {sent_mb:.1f} MB sent, {recv_mb:.1f} MB received"
        )

    def _handle_uptime(self, params: Dict) -> str:
        uptime = system_monitor.get_uptime()
        return f"System has been running for {uptime.get('uptime_string', 'N/A')}"

    def _handle_open_app(self, params: Dict) -> str:
        app = params.get("query", params.get("app_name", ""))
        if app:
            success = automation.open_application(app)
            if success:
                return f"Opening {app}."
            return f"I couldn't find {app}. Make sure it's installed."
        return "What application would you like me to open?"

    def _handle_open_folder(self, params: Dict) -> str:
        folder = params.get("query", "")
        if folder:
            # Try common locations
            home = Path.home()
            folder_map = {
                "documents": home / "Documents",
                "downloads": home / "Downloads",
                "desktop": home / "Desktop",
                "pictures": home / "Pictures",
                "music": home / "Music",
                "videos": home / "Videos",
            }
            folder_path = folder_map.get(folder.lower(), Path(folder))
            if automation.open_folder(str(folder_path)):
                return f"Opening {folder} folder."
            return f"Could not find the folder: {folder}"
        return "Which folder should I open?"

    def _handle_open_website(self, params: Dict) -> str:
        url = params.get("query", params.get("url", ""))
        if url:
            automation.open_website(url)
            return f"Opening {url}."
        return "What website should I open?"

    def _handle_search_google(self, params: Dict) -> str:
        query = params.get("query", "")
        if query:
            automation.search_google(query)
            return f"Searching Google for {query}."
        return "What should I search for?"

    def _handle_search_youtube(self, params: Dict) -> str:
        query = params.get("query", "")
        if query:
            automation.search_youtube(query)
            return f"Searching YouTube for {query}."
        return "What should I search for on YouTube?"

    def _handle_search_files(self, params: Dict) -> str:
        query = params.get("query", "")
        if query:
            results = automation.search_files(query)
            if results:
                file_list = "\n".join(str(p) for p in results[:5])
                return f"Found {len(results)} files:\n{file_list}"
            return f"No files found matching '{query}'."
        return "What file are you looking for?"

    def _handle_screenshot(self, params: Dict) -> str:
        path = automation.take_screenshot()
        if path:
            return f"Screenshot captured and saved."
        return "Failed to take screenshot."

    def _handle_lock_screen(self, params: Dict) -> str:
        automation.lock_screen()
        return "Locking your screen."

    def _handle_shutdown(self, params: Dict) -> str:
        automation.shutdown(delay=30)
        return "Shutting down in 30 seconds. Say 'cancel shutdown' to abort."

    def _handle_restart(self, params: Dict) -> str:
        automation.restart(delay=30)
        return "Restarting in 30 seconds. Say 'cancel shutdown' to abort."

    def _handle_volume_set(self, params: Dict) -> str:
        level = params.get("level", 50)
        automation.set_volume(level)
        return f"Volume set to {level}%."

    def _handle_mute(self, params: Dict) -> str:
        automation.mute()
        return "Audio toggled."

    def _handle_add_note(self, params: Dict) -> str:
        content = params.get("query", "")
        if content:
            note_id = db.add_note(content[:50], content)
            return f"Note saved. I'll remember that."
        return "What should I write down?"

    def _handle_get_notes(self, params: Dict) -> str:
        notes = db.get_notes()
        if notes:
            note_list = "\n".join(f"• {n['title']}" for n in notes[:5])
            return f"Here are your notes:\n{note_list}"
        return "You don't have any notes yet."

    def _handle_delete_note(self, params: Dict) -> str:
        return "Which note would you like me to delete?"

    def _handle_add_todo(self, params: Dict) -> str:
        task = params.get("query", "")
        if task:
            db.add_todo(task)
            return f"Added '{task}' to your todo list."
        return "What task should I add?"

    def _handle_get_todos(self, params: Dict) -> str:
        todos = db.get_todos()
        if todos:
            todo_list = "\n".join(
                f"{'✅' if t['completed'] else '⬜'} {t['title']}"
                for t in todos[:10]
            )
            return f"Your todos:\n{todo_list}"
        return "Your todo list is empty."

    def _handle_toggle_todo(self, params: Dict) -> str:
        return "Which task would you like to mark as complete?"

    def _handle_set_reminder(self, params: Dict) -> str:
        return "What would you like me to remind you about?"

    def _handle_set_alarm(self, params: Dict) -> str:
        return "What time should I set the alarm for?"

    def _handle_calculate(self, params: Dict) -> str:
        expr = params.get("query", "")
        if expr:
            try:
                # Safe evaluation
                result = eval(expr, {"__builtins__": {}}, {})
                return f"The result is {result}."
            except Exception:
                pass
        return "I couldn't calculate that."

    def _handle_weather(self, params: Dict) -> str:
        api_key = settings.get("weather_api_key", "")
        if not api_key:
            return "Weather API key not configured. You can set it in settings."
        try:
            import requests
            # Get location from IP
            loc_resp = requests.get("http://ip-api.com/json/", timeout=5)
            loc_data = loc_resp.json()
            city = loc_data.get("city", "London")

            url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
            resp = requests.get(url, timeout=5)
            data = resp.json()
            if resp.status_code == 200:
                temp = data["main"]["temp"]
                desc = data["weather"][0]["description"]
                return f"Weather in {city}: {temp}°C, {desc}"
            return "Could not fetch weather data."
        except Exception as e:
            logger.error(f"Weather error: {e}")
            return "Weather service is unavailable."

    def _handle_news(self, params: Dict) -> str:
        api_key = settings.get("news_api_key", "")
        if not api_key:
            return "News API key not configured. You can set it in settings."
        try:
            import requests
            url = f"https://newsapi.org/v2/top-headlines?country=us&apiKey={api_key}"
            resp = requests.get(url, timeout=5)
            data = resp.json()
            if resp.status_code == 200 and data.get("articles"):
                headlines = [
                    f"• {a['title']}"
                    for a in data["articles"][:5]
                ]
                return "Top headlines:\n" + "\n".join(headlines)
            return "Could not fetch news."
        except Exception as e:
            logger.error(f"News error: {e}")
            return "News service is unavailable."

    def _handle_ask_ai(self, params: Dict) -> str:
        query = params.get("query", "")
        if query:
            response = ai_engine.query(query)
            return response.content
        return "What would you like to ask?"

    def _handle_explain_code(self, params: Dict) -> str:
        return self._handle_ask_ai(params)

    def _handle_generate_code(self, params: Dict) -> str:
        return self._handle_ask_ai(params)

    def _handle_debug_code(self, params: Dict) -> str:
        return self._handle_ask_ai(params)

    def _handle_summarize(self, params: Dict) -> str:
        return self._handle_ask_ai(params)

    def _handle_git_help(self, params: Dict) -> str:
        return self._handle_ask_ai({"query": f"Git help: {params.get('query', '')}"})

    def _handle_python_help(self, params: Dict) -> str:
        return self._handle_ask_ai({"query": f"Python help: {params.get('query', '')}"})

    def _handle_sql_help(self, params: Dict) -> str:
        return self._handle_ask_ai({"query": f"SQL help: {params.get('query', '')}"})

    def _handle_docker_help(self, params: Dict) -> str:
        return self._handle_ask_ai({"query": f"Docker help: {params.get('query', '')}"})

    def _handle_save_memory(self, params: Dict) -> str:
        content = params.get("query", "")
        if content:
            memory_manager.long_term.store(content, namespace="user_facts")
            return "I'll remember that."
        return "What should I remember?"

    def _handle_get_memory(self, params: Dict) -> str:
        query = params.get("query", "")
        if query:
            memories = memory_manager.long_term.search(query)
            if memories:
                return "I remember: " + memories[0]["text"]
            return "I don't have any memories about that."
        return "What should I try to remember?"

    def _handle_clear_memory(self, params: Dict) -> str:
        memory_manager.clear()
        return "My memory has been cleared."


# ─── Global Command Processor Instance ───────────────────────────────────────
command_processor = CommandProcessor()

