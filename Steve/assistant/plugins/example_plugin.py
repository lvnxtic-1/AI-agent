"""
Example Plugin for Steve AI Assistant
======================================
Demonstrates the plugin system. Place custom plugins in this directory.
Each plugin must inherit from BasePlugin and implement required methods.
"""

from typing import Dict, Any, List
from assistant.plugins import BasePlugin, PluginInfo
from config import logger


class HelloWorldPlugin(BasePlugin):
    """
    A simple example plugin that demonstrates the plugin system.
    Provides greeting and utility commands.
    """

    def get_info(self) -> PluginInfo:
        return PluginInfo(
            name="HelloWorld",
            version="1.0.0",
            description="Example plugin with greeting and utility commands",
            author="Steve Team",
            commands=["hello", "goodbye", "ping", "echo", "caps"],
        )

    def initialize(self) -> bool:
        logger.info("HelloWorld plugin initialized successfully.")
        return True

    def execute(self, command: str, params: Dict[str, Any] = None) -> str:
        command = command.lower().strip()
        params = params or {}

        if command == "hello":
            return "Hello from the HelloWorld plugin! 👋"
        elif command == "goodbye":
            return "Goodbye from HelloWorld plugin! See you later! 👋"
        elif command == "ping":
            return "Pong! 🏓"
        elif command == "echo":
            text = params.get("text", params.get("query", "Hello!"))
            return f"Echo: {text}"
        elif command == "caps":
            text = params.get("text", params.get("query", ""))
            return text.upper() if text else "Nothing to capitalize!"
        else:
            raise NotImplementedError(f"Command '{command}' not implemented")

    @property
    def commands(self) -> List[str]:
        return ["hello", "goodbye", "ping", "echo", "caps"]

    def shutdown(self) -> None:
        logger.info("HelloWorld plugin shut down.")

