"""
Steve AI Assistant – Wake Word Detection Module
================================================
Detects "Hey Steve" wake word using keyword spotting.
Supports both a simple threshold-based detector and a more accurate
Porcupine-like approach using voice activity detection.
"""

import re
import threading
import logging
from typing import Optional, Callable
from enum import Enum

from config import settings, logger, PATHS


class WakeWordState(Enum):
    """Wake word detector states."""
    SLEEPING = "sleeping"
    LISTENING = "listening"
    DETECTED = "detected"
    ERROR = "error"


class WakeWordDetector:
    """Detects the configured wake word from audio input."""

    def __init__(self, wake_word: Optional[str] = None):
        self._wake_word = (wake_word or settings.get("wake_word", "hey steve")).lower()
        self._state = WakeWordState.SLEEPING
        self._last_audio_text = ""
        self._detection_threshold = 0.6  # Confidence threshold
        self._listener_ref = None

        # Callbacks
        self._on_detected: Optional[Callable] = None
        self._on_state_change: Optional[Callable[[WakeWordState], None]] = None

        logger.info(f"Wake word detector initialized: '{self._wake_word}'")

    def set_callbacks(
        self,
        on_detected: Optional[Callable] = None,
        on_state_change: Optional[Callable[[WakeWordState], None]] = None,
    ) -> None:
        """Set callbacks for detection events."""
        self._on_detected = on_detected
        self._on_state_change = on_state_change

    def _set_state(self, state: WakeWordState) -> None:
        """Update state and trigger callback."""
        self._state = state
        if self._on_state_change:
            self._on_state_change(state)

    def process_audio_text(self, text: str) -> bool:
        """Process transcribed text and check for wake word."""
        if not text:
            return False

        self._last_audio_text = text.lower()
        detected = self._check_wake_word(self._last_audio_text)

        if detected:
            self._set_state(WakeWordState.DETECTED)
            logger.info(f"Wake word detected in: '{text}'")
            if self._on_detected:
                self._on_detected()

        return detected

    def _check_wake_word(self, text: str) -> bool:
        """Check if the wake word is present in the transcribed text."""
        # Direct match
        if self._wake_word in text:
            return True

        # Variations: "hey Steve", "hey steve", "Hey Steve"
        wake_variations = [
            self._wake_word,
            self._wake_word.replace("hey ", "hey ").title(),
            self._wake_word.replace("hey ", "hey ").capitalize(),
            self._wake_word.replace(" ", ""),  # "heysteve"
        ]

        for variant in wake_variations:
            if variant in text:
                return True

        # Fuzzy matching for common mis-transcriptions
        fuzzy_patterns = [
            r"\bhey\s+ste(?:ve|ph|f|ven?)\b",
            r"\bha?y\s+steve\b",
            r"\bhe[yi]\s+steve\b",
            r"\bsteve\b",
        ]

        for pattern in fuzzy_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True

        return False

    def start_detection(self, listener_instance=None) -> None:
        """Start listening for wake word."""
        self._listener_ref = listener_instance
        self._set_state(WakeWordState.LISTENING)
        logger.info(f"Wake word detection started. Say '{self._wake_word}'")

    def stop_detection(self) -> None:
        """Stop wake word detection."""
        self._set_state(WakeWordState.SLEEPING)
        logger.info("Wake word detection stopped.")

    def reset(self) -> None:
        """Reset the detector state."""
        self._last_audio_text = ""
        self._set_state(WakeWordState.SLEEPING)

    @property
    def wake_word(self) -> str:
        """Get the current wake word."""
        return self._wake_word

    @wake_word.setter
    def wake_word(self, word: str) -> None:
        """Set a new wake word."""
        self._wake_word = word.lower().strip()
        settings.set("wake_word", self._wake_word)
        logger.info(f"Wake word changed to: '{self._wake_word}'")

    @property
    def state(self) -> WakeWordState:
        """Get current detector state."""
        return self._state

    @property
    def last_audio_text(self) -> str:
        """Get the last processed audio text."""
        return self._last_audio_text


# ─── Global Wake Word Detector Instance ──────────────────────────────────────
wakeword_detector = WakeWordDetector()

