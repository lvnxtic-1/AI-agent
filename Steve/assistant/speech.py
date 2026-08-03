"""
Steve AI Assistant – Speech Module (TTS)
=========================================
Handles text-to-speech output using pyttsx3 (offline) with fallback options.
"""

import queue
import threading
import logging
from typing import Optional, Callable
from enum import Enum

import pyttsx3

from config import settings, logger


class SpeechState(Enum):
    """Speech engine states."""
    IDLE = "idle"
    SPEAKING = "speaking"
    PAUSED = "paused"
    ERROR = "error"


class SpeechEngine:
    """Text-to-speech engine with queue-based async speaking."""

    def __init__(self):
        self._engine = None
        self._state = SpeechState.IDLE
        self._queue = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._on_start: Optional[Callable] = None
        self._on_end: Optional[Callable] = None
        self._on_error: Optional[Callable] = None
        self._lock = threading.Lock()
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the pyttsx3 engine."""
        try:
            self._engine = pyttsx3.init()
            # Configure voice
            voices = self._engine.getProperty("voices")
            voice_id = settings.get("tts_voice_id")
            if voice_id is not None and voice_id < len(voices):
                self._engine.setProperty("voice", voices[voice_id].id)
            self._engine.setProperty("rate", settings.get("tts_rate", 180))
            self._engine.setProperty("volume", settings.get("tts_volume", 1.0))

            # Start worker thread
            self._worker_thread = threading.Thread(
                target=self._process_queue, daemon=True, name="TTS-Worker"
            )
            self._worker_thread.start()
            logger.info("Speech engine initialized successfully.")
        except Exception as e:
            self._state = SpeechState.ERROR
            logger.error(f"Failed to initialize speech engine: {e}")

    def set_callbacks(self, on_start: Optional[Callable] = None,
                      on_end: Optional[Callable] = None,
                      on_error: Optional[Callable] = None) -> None:
        """Set callbacks for speech events."""
        self._on_start = on_start
        self._on_end = on_end
        self._on_error = on_error

    def _process_queue(self) -> None:
        """Process the speech queue in a background thread."""
        while not self._stop_event.is_set():
            try:
                text = self._queue.get(timeout=0.5)
                if text is None:
                    break

                with self._lock:
                    self._state = SpeechState.SPEAKING

                try:
                    if self._on_start:
                        self._on_start(text)
                    self._engine.say(text)
                    self._engine.runAndWait()
                    if self._on_end:
                        self._on_end()
                except Exception as e:
                    logger.error(f"Speech error: {e}")
                    if self._on_error:
                        self._on_error(str(e))

                with self._lock:
                    self._state = SpeechState.IDLE
                self._queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Queue processing error: {e}")

    def speak(self, text: str, wait: bool = False) -> None:
        """Speak the given text. If wait=True, blocks until done."""
        if not text or self._state == SpeechState.ERROR:
            return

        logger.info(f"Steve says: {text}")
        if wait:
            with self._lock:
                try:
                    if self._on_start:
                        self._on_start(text)
                    self._engine.say(text)
                    self._engine.runAndWait()
                    if self._on_end:
                        self._on_end()
                except Exception as e:
                    logger.error(f"Speech error: {e}")
                finally:
                    self._state = SpeechState.IDLE
        else:
            self._queue.put(text)

    def speak_async(self, text: str) -> None:
        """Non-blocking speak (alias for speak without wait)."""
        self.speak(text, wait=False)

    def stop(self) -> None:
        """Stop current speech and clear queue."""
        with self._lock:
            self._state = SpeechState.IDLE
            try:
                self._engine.stop()
            except Exception:
                pass

        # Clear queue
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except queue.Empty:
                break

        logger.debug("Speech stopped.")

    def pause(self) -> None:
        """Pause speech playback."""
        with self._lock:
            self._state = SpeechState.PAUSED
            try:
                self._engine.stop()
            except Exception:
                pass
        logger.debug("Speech paused.")

    def resume(self) -> None:
        """Resume speech playback."""
        with self._lock:
            self._state = SpeechState.IDLE
        logger.debug("Speech resumed.")

    @property
    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        with self._lock:
            return self._state == SpeechState.SPEAKING

    @property
    def state(self) -> SpeechState:
        """Get current speech state."""
        with self._lock:
            return self._state

    def set_rate(self, rate: int) -> None:
        """Set speech rate (words per minute)."""
        with self._lock:
            try:
                self._engine.setProperty("rate", rate)
                logger.debug(f"Speech rate set to {rate}")
            except Exception as e:
                logger.error(f"Failed to set rate: {e}")

    def set_volume(self, volume: float) -> None:
        """Set speech volume (0.0 - 1.0)."""
        with self._lock:
            try:
                self._engine.setProperty("volume", max(0.0, min(1.0, volume)))
                logger.debug(f"Speech volume set to {volume}")
            except Exception as e:
                logger.error(f"Failed to set volume: {e}")

    def set_voice(self, voice_id: int) -> None:
        """Set voice by index."""
        try:
            voices = self._engine.getProperty("voices")
            if 0 <= voice_id < len(voices):
                with self._lock:
                    self._engine.setProperty("voice", voices[voice_id].id)
                settings.set("tts_voice_id", voice_id)
                logger.info(f"Voice set to index {voice_id}")
        except Exception as e:
            logger.error(f"Failed to set voice: {e}")

    def get_voices(self) -> list:
        """Get available voices."""
        try:
            return self._engine.getProperty("voices")
        except Exception as e:
            logger.error(f"Failed to get voices: {e}")
            return []

    def shutdown(self) -> None:
        """Clean shutdown of the speech engine."""
        self._stop_event.set()
        self._queue.put(None)  # Signal worker to stop
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2.0)
        try:
            self._engine.stop()
        except Exception:
            pass
        logger.info("Speech engine shut down.")


# ─── Global Speech Engine Instance ───────────────────────────────────────────
speech_engine = SpeechEngine()

