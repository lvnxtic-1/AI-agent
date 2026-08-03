"""
Steve AI Assistant – Plugin System
===================================
A dynamic plugin loader that allows extending Steve's capabilities
with third-party or custom plugins.

NOTE: This package (`assistant/plugins/__init__.py`) is the canonical
plugin system.  The old sibling module `assistant/plugins.py` is shadowed
by this package directory on import and is no longer used.
"""

import importlib
import importlib.util
import inspect
import logging
import pkgutil
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

from config import settings, logger, PATHS


@dataclass
class PluginInfo:
    """Metadata about a loaded plugin."""
    name: str
    version: str
    description: str
    author: str = "Unknown"
    enabled: bool = True
    commands: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)


class BasePlugin(ABC):
    """Abstract base class that all plugins must inherit from."""

    @abstractmethod
    def get_info(self) -> PluginInfo:
        """Return plugin metadata."""
        pass

    @abstractmethod
    def initialize(self) -> bool:
        """Initialize the plugin. Return True on success."""
        pass

    def execute(self, command: str, params: Dict[str, Any] = None) -> str:
        """Execute a plugin command. Override for custom handling."""
        raise NotImplementedError("Plugins must implement execute() or handle_command()")

    def shutdown(self) -> None:
        """Cleanup when plugin is unloaded."""
        pass

    @property
    def commands(self) -> List[str]:
        """Return list of supported commands."""
        return []


class PluginManager:
    """Manages loading, unloading, and executing plugins."""

    def __init__(self):
        self._plugins: Dict[str, BasePlugin] = {}
        self._plugin_info: Dict[str, PluginInfo] = {}
        self._plugin_classes: Dict[str, type] = {}  # name -> class
        self._command_map: Dict[str, str] = {}  # command -> plugin_name
        self._initialized = False

    def discover_plugins(self) -> Dict[str, PluginInfo]:
        """Discover available plugins in the plugins directory."""
        discovered = {}
        plugins_dir = PATHS["plugins"]

        if not plugins_dir.exists():
            logger.warning(f"Plugins directory not found: {plugins_dir}")
            return discovered

        # Scan for Python files
        for file_path in plugins_dir.glob("*.py"):
            if file_path.name.startswith("_"):
                continue

            try:
                module_name = f"assistant.plugins.{file_path.stem}"
                if module_name not in sys.modules:
                    spec = importlib.util.spec_from_file_location(module_name, file_path)
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        sys.modules[module_name] = module
                        spec.loader.exec_module(module)

                        # Find plugin classes
                        for name, obj in inspect.getmembers(module):
                            if (inspect.isclass(obj) and
                                issubclass(obj, BasePlugin) and
                                obj is not BasePlugin):
                                    info = obj().get_info()
                                    discovered[info.name] = info
                                    self._plugin_classes[info.name] = obj

            except Exception as e:
                logger.warning(f"Failed to discover plugin {file_path.name}: {e}")

        logger.info(f"Discovered {len(discovered)} plugins")
        return discovered

    def load_plugin(self, plugin_class: type) -> bool:
        """Load a plugin by its class."""
        try:
            instance = plugin_class()
            info = instance.get_info()

            if info.name in self._plugins:
                logger.warning(f"Plugin already loaded: {info.name}")
                return False

            if not settings.get("plugins_enabled", True):
                logger.info("Plugins are disabled.")
                return False

            # Check if plugin is allowed
            allowed = settings.get("allowed_plugins", [])
            if allowed and info.name not in allowed:
                logger.info(f"Plugin not in allowed list: {info.name}")
                return False

            # Initialize
            if not instance.initialize():
                logger.error(f"Plugin initialization failed: {info.name}")
                return False

            self._plugins[info.name] = instance
            self._plugin_info[info.name] = info

            # Register commands
            for cmd in info.commands:
                self._command_map[cmd.lower()] = info.name

            logger.info(f"Plugin loaded: {info.name} v{info.version}")
            return True

        except Exception as e:
            logger.error(f"Failed to load plugin: {e}")
            return False

    def load_all(self) -> int:
        """Load all discovered and enabled plugins."""
        discovered = self.discover_plugins()
        count = 0

        for name, cls in self._plugin_classes.items():
            try:
                if self.load_plugin(cls):
                    count += 1
            except Exception as e:
                logger.error(f"Failed to load plugin {name}: {e}")

        self._initialized = True
        logger.info(f"Loaded {count} plugins")
        return count

    def unload_plugin(self, name: str) -> bool:
        """Unload a plugin by name."""
        if name in self._plugins:
            try:
                self._plugins[name].shutdown()
                info = self._plugin_info.get(name)
                if info:
                    for cmd in info.commands:
                        self._command_map.pop(cmd.lower(), None)
                del self._plugins[name]
                self._plugin_info.pop(name, None)
                logger.info(f"Plugin unloaded: {name}")
                return True
            except Exception as e:
                logger.error(f"Failed to unload plugin {name}: {e}")
        return False

    def execute_command(self, command: str, params: Dict[str, Any] = None) -> str:
        """Execute a command by dispatching to the appropriate plugin."""
        cmd_lower = command.lower()

        # Direct command match
        if cmd_lower in self._command_map:
            plugin_name = self._command_map[cmd_lower]
            plugin = self._plugins.get(plugin_name)
            if plugin:
                return plugin.execute(command, params)

        # Search all plugins for command handler
        for name, plugin in self._plugins.items():
            try:
                result = plugin.execute(command, params)
                return result
            except NotImplementedError:
                continue
            except Exception as e:
                logger.warning(f"Plugin {name} command error: {e}")

        return f"No plugin found for command: {command}"

    def get_plugin(self, name: str) -> Optional[BasePlugin]:
        """Get a loaded plugin by name."""
        return self._plugins.get(name)

    def get_all_plugins(self) -> Dict[str, PluginInfo]:
        """Get info about all loaded plugins."""
        return dict(self._plugin_info)

    def is_loaded(self, name: str) -> bool:
        """Check if a plugin is loaded."""
        return name in self._plugins

    def disable(self, name: str) -> bool:
        """Disable a plugin."""
        if name in self._plugin_info:
            self._plugin_info[name].enabled = False
            self.unload_plugin(name)
            return True
        return False

    def enable(self, name: str) -> bool:
        """Enable a previously disabled plugin."""
        discovered = self.discover_plugins()
        if name in discovered:
            cls = self._plugin_classes.get(name)
            if cls:
                return self.load_plugin(cls)
        return False

    def shutdown_all(self) -> None:
        """Shutdown all plugins."""
        for name in list(self._plugins.keys()):
            self.unload_plugin(name)
        logger.info("All plugins shut down.")

    @property
    def plugin_count(self) -> int:
        return len(self._plugins)

    @property
    def command_count(self) -> int:
        return len(self._command_map)


# ─── Example Plugin ──────────────────────────────────────────────────────────
# This demonstrates how to create a plugin. Users can add more in plugins/ directory.

class ExamplePlugin(BasePlugin):
    """Example plugin to demonstrate the plugin system."""

    def get_info(self) -> PluginInfo:
        return PluginInfo(
            name="ExamplePlugin",
            version="1.0.0",
            description="An example plugin for Steve",
            author="Steve Team",
            commands=["example", "hello", "ping"],
        )

    def initialize(self) -> bool:
        logger.info("Example plugin initialized.")
        return True

    def execute(self, command: str, params: Dict[str, Any] = None) -> str:
        command = command.lower()
        if command == "hello":
            return "Hello from ExamplePlugin! 👋"
        elif command == "ping":
            return "Pong! 🏓"
        elif command == "example":
            return f"This is an example plugin. Params: {params}"
        return f"Unknown command: {command}"

    def shutdown(self) -> None:
        logger.info("Example plugin shut down.")


# ─── Global Plugin Manager Instance ──────────────────────────────────────────
plugin_manager = PluginManager()

