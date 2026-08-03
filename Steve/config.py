"""
Steve AI Assistant – Configuration Module
===========================================
Central configuration for the Steve AI Assistant.
All settings, paths, and constants are defined here.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field, asdict
from cryptography.fernet import Fernet


# ─── Base Directory ───────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
PLUGINS_DIR = BASE_DIR / "assistant" / "plugins"

# Ensure directories exist
for _dir in [ASSETS_DIR, DATA_DIR, LOGS_DIR, PLUGINS_DIR]:
    _dir.mkdir(parents=True, exist_ok=True)


# ─── Logging Configuration ────────────────────────────────────────────────────
LOG_FILE = LOGS_DIR / "steve.log"
LOG_LEVEL = logging.DEBUG
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s"

logging.basicConfig(
    level=LOG_LEVEL,
    format=LOG_FORMAT,
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("Steve")

# Quiet noisy third-party loggers to keep the real-time console clean.
for _lib_logger in (
    "comtypes", "urllib3", "requests", "charset_normalizer",
    "PIL", "PIL.PngImagePlugin", "speech_recognition",
):
    logging.getLogger(_lib_logger).setLevel(logging.WARNING)


# ─── Security ─────────────────────────────────────────────────────────────────
def _get_or_create_key(key_path: Path) -> bytes:
    """Retrieve or generate an encryption key."""
    if key_path.exists():
        return key_path.read_bytes()
    key = Fernet.generate_key()
    key_path.write_bytes(key)
    return key


ENCRYPTION_KEY = _get_or_create_key(DATA_DIR / ".secret.key")
cipher = Fernet(ENCRYPTION_KEY)


# ─── App Settings ─────────────────────────────────────────────────────────────
@dataclass
class AppSettings:
    """Application settings with defaults."""
    # General
    app_name: str = "Steve AI Assistant"
    app_version: str = "1.0.0"
    developer_mode: bool = False
    theme: str = "dark"  # "dark" | "light" | "auto"

    # Voice
    wake_word: str = "hey steve"
    voice_activation: bool = True
    stt_engine: str = "whisper"  # "whisper" | "google" | "sphinx"
    tts_engine: str = "pyttsx3"  # "pyttsx3" | "edge"
    tts_voice_id: Optional[int] = None
    tts_rate: int = 180
    tts_volume: float = 1.0
    continuous_listening: bool = False
    voice_confirmation: bool = True

    # AI / LLM
    llm_provider: str = "ollama"  # "ollama" | "openai" | "anthropic"
    ollama_model: str = "llama3.2"
    ollama_host: str = "http://127.0.0.1:11434"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-haiku-20240307"
    temperature: float = 0.7
    max_tokens: int = 2048
    context_window: int = 10

    # Memory
    memory_enabled: bool = True
    memory_encryption: bool = True
    memory_retention_days: int = 365

    # Automation
    browser_path: str = ""
    terminal_path: str = "cmd.exe"
    editor_path: str = "code"

    # Vision
    camera_enabled: bool = True
    face_recognition: bool = False

    # UI
    window_width: int = 1200
    window_height: int = 800
    opacity: float = 0.95
    animation_speed: float = 1.0

    # Plugins
    plugins_enabled: bool = True
    allowed_plugins: list = field(default_factory=list)

    # API Keys
    weather_api_key: str = ""
    news_api_key: str = ""


# ─── Settings Manager ─────────────────────────────────────────────────────────
class SettingsManager:
    """Manages loading, saving, and accessing application settings."""

    def __init__(self):
        self.settings_path = DATA_DIR / "settings.json"
        self._settings = AppSettings()
        self._load()

    def _load(self) -> None:
        """Load settings from disk."""
        try:
            if self.settings_path.exists():
                data = json.loads(self.settings_path.read_text(encoding="utf-8"))
                # Only update fields that exist in the dataclass
                valid_keys = {f.name for f in self._settings.__dataclass_fields__.values()}
                filtered = {k: v for k, v in data.items() if k in valid_keys}
                self._settings = AppSettings(**filtered)
                logger.info("Settings loaded successfully.")
        except Exception as e:
            logger.warning(f"Failed to load settings: {e}. Using defaults.")

    def save(self) -> None:
        """Save current settings to disk."""
        try:
            data = asdict(self._settings)
            self.settings_path.write_text(
                json.dumps(data, indent=4, default=str), encoding="utf-8"
            )
            logger.info("Settings saved successfully.")
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting value by key."""
        return getattr(self._settings, key, default)

    def set(self, key: str, value: Any) -> None:
        """Set a setting value by key and save."""
        if hasattr(self._settings, key):
            setattr(self._settings, key, value)
            self.save()
        else:
            logger.warning(f"Unknown setting: {key}")

    def get_all(self) -> Dict[str, Any]:
        """Return all settings as a dictionary."""
        return asdict(self._settings)

    def reset(self) -> None:
        """Reset settings to defaults."""
        self._settings = AppSettings()
        self.save()
        logger.info("Settings reset to defaults.")


# ─── Global Instance ──────────────────────────────────────────────────────────
settings = SettingsManager()


# ─── App Paths ────────────────────────────────────────────────────────────────
PATHS = {
    "base": BASE_DIR,
    "assets": ASSETS_DIR,
    "data": DATA_DIR,
    "logs": LOGS_DIR,
    "plugins": PLUGINS_DIR,
    "database": DATA_DIR / "steve.db",
    "memory": DATA_DIR / "memory.json",
    "settings": DATA_DIR / "settings.json",
    "credentials": DATA_DIR / "credentials.enc",
    "icon": ASSETS_DIR / "icon.png",
    "wake_word_model": ASSETS_DIR / "wake_word_model.pth",
}


# ─── Color Theme ──────────────────────────────────────────────────────────────
class Theme:
    """UI color palette for Steve."""

    # Dark Theme
    DARK_BG = "#0a0a0f"
    DARK_SECONDARY = "#14141f"
    DARK_TERTIARY = "#1e1e2e"
    DARK_CARD = "#181825"

    DARK_TEXT = "#e0e0e0"
    DARK_TEXT_SECONDARY = "#a0a0b0"
    DARK_TEXT_MUTED = "#606070"

    DARK_PRIMARY = "#0078d4"
    DARK_PRIMARY_HOVER = "#1a8ad4"
    DARK_ACCENT = "#00d4aa"
    DARK_SUCCESS = "#4caf50"
    DARK_WARNING = "#ff9800"
    DARK_ERROR = "#f44336"
    DARK_INFO = "#2196f3"

    DARK_BORDER = "#2a2a3a"
    DARK_INPUT_BG = "#1a1a2e"

    # Light Theme
    LIGHT_BG = "#f5f5f5"
    LIGHT_SECONDARY = "#ffffff"
    LIGHT_TERTIARY = "#e8e8e8"
    LIGHT_CARD = "#ffffff"

    LIGHT_TEXT = "#1a1a2e"
    LIGHT_TEXT_SECONDARY = "#505060"
    LIGHT_TEXT_MUTED = "#909098"

    LIGHT_PRIMARY = "#0078d4"
    LIGHT_PRIMARY_HOVER = "#006abc"
    LIGHT_ACCENT = "#00a884"
    LIGHT_SUCCESS = "#4caf50"
    LIGHT_WARNING = "#ff9800"
    LIGHT_ERROR = "#f44336"
    LIGHT_INFO = "#2196f3"

    LIGHT_BORDER = "#d0d0d0"
    LIGHT_INPUT_BG = "#f0f0f0"

    @classmethod
    def get(cls, theme_mode: str = "dark") -> Dict[str, str]:
        """Return the color palette for the given theme mode."""
        if theme_mode == "light":
            return {
                key.replace("LIGHT_", "").lower(): getattr(cls, key)
                for key in dir(cls) if key.startswith("LIGHT_")
            }
        return {
            key.replace("DARK_", "").lower(): getattr(cls, key)
            for key in dir(cls) if key.startswith("DARK_")
        }


# ─── Ready ────────────────────────────────────────────────────────────────────
logger.info(f"Steve AI Assistant v{AppSettings.app_version} configuration loaded.")

