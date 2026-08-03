"""
Steve AI Assistant – Listen Module (STT)
=========================================
Handles speech-to-text using Faster-Whisper (offline) with Google STT fallback.
"""

import io
import wave
import queue
import threading
import logging
from typing import Optional, Callable
from enum import Enum
from dataclasses import dataclass

import speech_recognition as sr
import numpy as np

from config import settings, logger


class ListenState(Enum):
    """Listening states."""
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    ERROR = "error"


@dataclass
class AudioInput:
    """Represents captured audio input."""
    raw_data: bytes
    sample_rate: int = 16000
    sample_width: int = 2
    duration: float = 0.0


class Listener:
    """Speech-to-text listener with offline Whisper support and fallback."""

    def __init__(self):
        self._recognizer = sr.Recognizer()
        self._microphone = None  # Set lazily in _initialize (may be unavailable)
        self._mic_available = False
        self._state = ListenState.IDLE
        self._whisper_model = None
        self._audio_queue = queue.Queue()
        self._result_queue = queue.Queue()
        self._stop_event = threading.Event()
        self._listener_thread: Optional[threading.Thread] = None
        self._processor_thread: Optional[threading.Thread] = None

        # Callbacks
        self._on_audio_captured: Optional[Callable] = None
        self._on_transcription: Optional[Callable[[str, bool], None]] = None
        self._on_error: Optional[Callable[[str], None]] = None
        self._on_state_change: Optional[Callable[[ListenState], None]] = None

        # Calibration
        self._ambient_noise_level = None
        self._calibrated = False

        # Configuration
        self._energy_threshold = 300
        self._pause_threshold = 0.8
        self._phrase_threshold = 0.3
        self._timeout = 5.0
        self._phrase_time_limit = 10.0

        self._initialize()

    def _initialize(self) -> None:
        """Initialize the recognizer and calibrate microphone."""
        try:
            # Adjust recognizer settings
            self._recognizer.energy_threshold = self._energy_threshold
            self._recognizer.pause_threshold = self._pause_threshold
            self._recognizer.phrase_threshold = self._phrase_threshold

            # Try to initialize the microphone (requires PyAudio)
            try:
                self._microphone = sr.Microphone()
            except Exception as e:
                logger.warning(f"Microphone unavailable: {e}. Voice input disabled.")
                self._microphone = None
                self._mic_available = False
                self._state = ListenState.ERROR
                return

            # Calibrate for ambient noise
            logger.info("Calibrating microphone for ambient noise...")
            with self._microphone as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=1.5)
                self._ambient_noise_level = self._recognizer.energy_threshold
            self._calibrated = True
            self._mic_available = True
            logger.info(f"Microphone calibrated. Energy threshold: {self._ambient_noise_level}")

            # Start background threads
            self._start_threads()

        except Exception as e:
            self._state = ListenState.ERROR
            self._mic_available = False
            self._microphone = None
            logger.error(f"Failed to initialize listener: {e}")

    def _start_threads(self) -> None:
        """Start background listening and processing threads."""
        self._listener_thread = threading.Thread(
            target=self._listen_loop, daemon=True, name="STT-Listener"
        )
        self._processor_thread = threading.Thread(
            target=self._process_loop, daemon=True, name="STT-Processor"
        )
        self._listener_thread.start()
        self._processor_thread.start()
        logger.debug("Listener threads started.")

    def set_callbacks(
        self,
        on_transcription: Optional[Callable[[str, bool], None]] = None,
        on_audio_captured: Optional[Callable] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_state_change: Optional[Callable[[ListenState], None]] = None,
    ) -> None:
        """Set callbacks for transcription events."""
        self._on_transcription = on_transcription
        self._on_audio_captured = on_audio_captured
        self._on_error = on_error
        self._on_state_change = on_state_change

    def _set_state(self, state: ListenState) -> None:
        """Update state and trigger callback."""
        self._state = state
        if self._on_state_change:
            self._on_state_change(state)

    def _listen_loop(self) -> None:
        """Background loop that captures audio."""
        while not self._stop_event.is_set():
            try:
                if self._state != ListenState.LISTENING:
                    threading.Event().wait(0.1)
                    continue

                with self._microphone as source:
                    self._set_state(ListenState.LISTENING)
                    audio = self._recognizer.listen(
                        source,
                        timeout=self._timeout,
                        phrase_time_limit=self._phrase_time_limit,
                    )

                if audio and len(audio.frame_data) > 0:
                    if self._on_audio_captured:
                        self._on_audio_captured(audio)
                    self._audio_queue.put(audio)
                    self._set_state(ListenState.PROCESSING)

            except sr.WaitTimeoutError:
                continue
            except Exception as e:
                logger.error(f"Listen error: {e}")
                if self._on_error:
                    self._on_error(str(e))
                self._set_state(ListenState.ERROR)
                threading.Event().wait(1.0)

    def _process_loop(self) -> None:
        """Background loop that processes audio to text."""
        while not self._stop_event.is_set():
            try:
                audio = self._audio_queue.get(timeout=0.5)
                if audio is None:
                    break

                text = self._transcribe(audio)
                if text:
                    if self._on_transcription:
                        self._on_transcription(text, False)

                self._set_state(ListenState.LISTENING)
                self._audio_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Process error: {e}")

    def _transcribe(self, audio: sr.AudioData) -> Optional[str]:
        """Transcribe audio to text using the configured engine."""
        engine = settings.get("stt_engine", "whisper")

        try:
            if engine == "whisper":
                return self._transcribe_whisper(audio)
            elif engine == "google":
                return self._transcribe_google(audio)
            else:
                return self._transcribe_sphinx(audio)
        except Exception as e:
            logger.warning(f"STT error with {engine}: {e}. Trying fallback...")
            return self._transcribe_google(audio)

    def _load_whisper_model(self):
        """Lazy-load the Whisper model."""
        if self._whisper_model is None:
            try:
                from faster_whisper import WhisperModel
                logger.info("Loading Faster-Whisper model (base)...")
                self._whisper_model = WhisperModel("base", device="cpu",
                                                   compute_type="int8")
                logger.info("Whisper model loaded.")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}")
                raise
        return self._whisper_model

    def _transcribe_whisper(self, audio: sr.AudioData) -> Optional[str]:
        """Transcribe using Faster-Whisper (offline)."""
        try:
            model = self._load_whisper_model()

            # Convert audio to numpy array
            audio_data = np.frombuffer(audio.get_raw_data(), dtype=np.int16).astype(np.float32) / 32768.0

            segments, info = model.transcribe(audio_data, beam_size=5, language="en")
            text = " ".join(segment.text for segment in segments).strip()

            if text:
                logger.debug(f"Whisper transcribed: {text}")
                return text
            return None

        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            return None

    def _transcribe_google(self, audio: sr.AudioData) -> Optional[str]:
        """Transcribe using Google STT (online fallback)."""
        try:
            text = self._recognizer.recognize_google(audio)
            logger.debug(f"Google transcribed: {text}")
            return text
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            logger.error(f"Google STT error: {e}")
            return None

    def _transcribe_sphinx(self, audio: sr.AudioData) -> Optional[str]:
        """Transcribe using CMU Sphinx (offline, less accurate)."""
        try:
            text = self._recognizer.recognize_sphinx(audio)
            logger.debug(f"Sphinx transcribed: {text}")
            return text
        except sr.UnknownValueError:
            return None
        except Exception as e:
            logger.error(f"Sphinx error: {e}")
            return None

    def start_listening(self) -> None:
        """Start continuous listening."""
        if self._state == ListenState.ERROR:
            logger.warning("Cannot start listening - in error state.")
            return
        self._set_state(ListenState.LISTENING)
        logger.info("Listening started.")

    def stop_listening(self) -> None:
        """Stop continuous listening."""
        self._set_state(ListenState.IDLE)
        logger.info("Listening stopped.")

    def listen_once(self, timeout: float = 5.0) -> Optional[str]:
        """Listen for a single phrase and return transcribed text."""
        if not self._mic_available or self._microphone is None:
            return None
        try:
            with self._microphone as source:
                logger.debug("Listening for single phrase...")
                audio = self._recognizer.listen(source, timeout=timeout,
                                                phrase_time_limit=10.0)
                return self._transcribe(audio)
        except sr.WaitTimeoutError:
            return None
        except Exception as e:
            logger.error(f"Listen once error: {e}")
            return None

    def listen_for_wake_word(self, wake_word: str, timeout: float = None) -> bool:
        """Listen specifically for the wake word."""
        if not self._mic_available or self._microphone is None:
            return False
        text = self.listen_once(timeout=timeout or self._timeout)
        if text:
            return wake_word.lower() in text.lower()
        return False

    @property
    def is_listening(self) -> bool:
        """Check if currently listening."""
        return self._state == ListenState.LISTENING

    @property
    def state(self) -> ListenState:
        """Get current listener state."""
        return self._state

    @property
    def ambient_noise_level(self) -> Optional[float]:
        """Get the calibrated ambient noise level."""
        return self._ambient_noise_level

    def recalibrate(self) -> None:
        """Recalibrate the microphone for ambient noise."""
        try:
            with self._microphone as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=2.0)
                self._ambient_noise_level = self._recognizer.energy_threshold
            logger.info(f"Recalibrated. Energy threshold: {self._ambient_noise_level}")
        except Exception as e:
            logger.error(f"Recalibration failed: {e}")

    def shutdown(self) -> None:
        """Clean shutdown of the listener."""
        self._stop_event.set()
        self._audio_queue.put(None)  # Signal processor to stop
        logger.info("Listener shut down.")


# ─── Global Listener Instance ────────────────────────────────────────────────
listener = Listener()

