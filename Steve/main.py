"""
Steve AI Assistant – Main Entry Point
======================================
Master control module that initializes and coordinates all subsystems.
Run this file to start Steve.
"""

import sys
import os
import threading
import time
import signal
from typing import Optional
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings, logger, PATHS
from assistant.speech import speech_engine, SpeechState
from assistant.listen import listener, ListenState
from assistant.wakeword import wakeword_detector, WakeWordState
from assistant.ai import ai_engine
from assistant.commands import command_processor
from assistant.database import db
from assistant.automation import automation
from assistant.memory import memory_manager
from assistant.system_monitor import system_monitor
from assistant.plugins import plugin_manager


class SteveAssistant:
    """
    Master controller for the Steve AI Assistant.
    Initializes, coordinates, and manages all subsystems.
    """

    def __init__(self, headless: bool = False):
        self.headless = headless
        self._running = False
        self._voice_thread: Optional[threading.Thread] = None
        self._reminder_thread: Optional[threading.Thread] = None

        logger.info("=" * 60)
        logger.info("Steve AI Assistant v%s", settings.get("app_version", "1.0.0"))
        logger.info("=" * 60)

    # ─── Initialization ──────────────────────────────────────────────────

    def initialize(self) -> bool:
        """Initialize all subsystems."""
        try:
            logger.info("Initializing Steve subsystems...")

            # 1. Database (lightweight, quick)
            logger.info("✓ Database initialized")

            # 2. Speech Engine
            logger.info("✓ Speech engine ready")

            # 3. Listener
            if not listener.state == ListenState.ERROR:
                logger.info("✓ Listener ready")
            else:
                logger.warning("⚠ Listener has errors. Check microphone.")

            # 4. Wake word detector
            wakeword_detector.set_callbacks(
                on_detected=self._on_wake_word_detected
            )
            logger.info("✓ Wake word detector ready")

            # 5. AI Engine
            ai_status = ai_engine.check_ollama_status()
            if ai_status["status"] == "running":
                logger.info(f"✓ Ollama connected - {ai_status.get('model_count', 0)} models available")
            else:
                logger.warning(f"⚠ Ollama: {ai_status.get('message', 'Not connected')}")

            # 6. Plugins
            plugin_count = plugin_manager.load_all()
            logger.info(f"✓ Plugin manager loaded ({plugin_count} plugins)")

            # 7. Memory
            memory_stats = memory_manager.stats
            logger.info(f"✓ Memory manager ready ({memory_stats['long_term_count']} long-term memories)")

            logger.info("All subsystems initialized successfully.")
            return True

        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            return False

    # ─── Running ─────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start Steve's main loop."""
        if not self.initialize():
            logger.error("Failed to initialize. Exiting.")
            return

        self._running = True

        logger.info("\n" + "=" * 60)
        logger.info("Steve is now running!")
        logger.info(f"Wake word: '{settings.get('wake_word', 'hey steve')}'")
        logger.info("Say the wake word or type commands.")
        logger.info("Press Ctrl+C to exit.")
        logger.info("=" * 60 + "\n")

        # Start background services
        self._start_services()

        if self.headless:
            self._voice_interaction_loop()
        else:
            self._run_gui()

    def _start_services(self) -> None:
        """Start background services."""
        # Reminder checker
        self._reminder_thread = threading.Thread(
            target=self._check_reminders, daemon=True, name="Reminder-Checker"
        )
        self._reminder_thread.start()

        # Auto-start wake word detection
        if settings.get("voice_activation", True):
            wakeword_detector.start_detection()

    def _run_gui(self) -> None:
        """Launch the GUI application."""
        try:
            from gui.app import run_gui
            run_gui()
        except Exception as e:
            logger.error(f"Failed to launch GUI: {e}")
            logger.info("Falling back to voice/text mode...")
            self._voice_interaction_loop()

    # ─── Wake Word Handler ──────────────────────────────────────────────

    def _on_wake_word_detected(self) -> None:
        """Handle wake word detection."""
        logger.info("Wake word detected!")
        speech_engine.speak("Yes? I'm listening.")

        # Listen for command
        command = listener.listen_once(timeout=10.0)
        if command:
            logger.info(f"Command received: {command}")
            self._process_command(command)
        else:
            speech_engine.speak("I didn't catch that. Say the wake word again.")

    # ─── Command Processing ─────────────────────────────────────────────

    def _process_command(self, text: str) -> None:
        """Process a command and speak the response."""
        try:
            response = command_processor.execute(text)
            if response:
                speech_engine.speak(response)
                logger.info(f"Response: {response[:100]}...")
        except Exception as e:
            logger.error(f"Command processing error: {e}")
            speech_engine.speak("I encountered an error processing that command.")

    # ─── Voice Interaction Loop ─────────────────────────────────────────

    def _voice_interaction_loop(self) -> None:
        """Main voice/text interaction loop."""
        print("\nSteve is listening for voice commands...")
        print("Type 'exit' to quit, 'help' for commands.\n")

        while self._running:
            try:
                # Check for typed input
                if os.name == 'nt':
                    import msvcrt
                    if msvcrt.kbhit():
                        text = input("You: ").strip()
                        if text.lower() in ('exit', 'quit', 'bye'):
                            self.stop()
                            break
                        if text:
                            self._process_command(text)
                else:
                    # Unix-like systems
                    import select
                    if select.select([sys.stdin], [], [], 0.1)[0]:
                        text = sys.stdin.readline().strip()
                        if text.lower() in ('exit', 'quit', 'bye'):
                            self.stop()
                            break
                        if text:
                            self._process_command(text)

                time.sleep(0.1)

            except KeyboardInterrupt:
                self.stop()
                break
            except Exception as e:
                logger.error(f"Interaction loop error: {e}")
                time.sleep(1)

    # ─── Background Services ────────────────────────────────────────────

    def _check_reminders(self) -> None:
        """Background thread to check and fire reminders."""
        while self._running:
            try:
                reminders = db.get_due_reminders()
                for reminder in reminders:
                    message = f"Reminder: {reminder['title']} - {reminder['message']}"
                    logger.info(f"Firing reminder: {message}")
                    speech_engine.speak(message)
                    db.dismiss_reminder(reminder["id"])
                time.sleep(15)  # Check every 15 seconds
            except Exception as e:
                logger.error(f"Reminder check error: {e}")
                time.sleep(30)

    # ─── Shutdown ───────────────────────────────────────────────────────

    def stop(self) -> None:
        """Gracefully shut down all subsystems."""
        logger.info("\nShutting down Steve...")

        self._running = False

        # Stop voice
        listener.stop_listening()
        speech_engine.stop()

        # Stop wake word detection
        wakeword_detector.stop_detection()

        # Save memory
        settings.save()

        # Plugin cleanup
        plugin_manager.shutdown_all()

        # Database cleanup
        db.close()

        logger.info("Steve shut down successfully.")
        print("\nSteve has been shut down. Goodbye!")


# ─── CLI Entry Point ─────────────────────────────────────────────────────────

def main():
    """Main entry point with argument parsing."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Steve AI Assistant - Your Windows Desktop AI"
    )
    parser.add_argument(
        "--headless", "-H",
        action="store_true",
        help="Run in headless (voice/text only) mode without GUI"
    )
    parser.add_argument(
        "--debug", "-D",
        action="store_true",
        help="Enable debug logging"
    )
    parser.add_argument(
        "--version", "-V",
        action="store_true",
        help="Show version and exit"
    )

    args = parser.parse_args()

    if args.version:
        print(f"Steve AI Assistant v{settings.get('app_version', '1.0.0')}")
        sys.exit(0)

    if args.debug:
        logger.setLevel("DEBUG")
        for handler in logger.handlers:
            handler.setLevel("DEBUG")

    # Create and start Steve
    steve = SteveAssistant(headless=args.headless)

    try:
        steve.start()
    except KeyboardInterrupt:
        steve.stop()
    except Exception as e:
        logger.critical(f"Fatal error: {e}")
        steve.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()

