"""
Steve AI Assistant – AI / LLM Module
=====================================
Handles communication with local (Ollama) and cloud LLM providers.
Manages prompt construction, response parsing, and streaming.
"""

import json
import re
import threading
from typing import Optional, Callable, Generator, List, Dict, Any
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

import requests

from config import settings, logger
from assistant.memory import memory_manager


class AIProvider(Enum):
    """Supported AI providers."""
    OLLAMA = "ollama"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


@dataclass
class AIResponse:
    """Structured response from the AI."""
    content: str
    provider: AIProvider
    model: str
    tokens_used: int = 0
    finish_reason: str = "stop"
    timestamp: str = ""


class AIEngine:
    """Main AI engine that interfaces with LLM providers."""

    def __init__(self):
        self._provider = AIProvider(settings.get("llm_provider", "ollama"))
        self._model = self._get_default_model()
        self._system_prompt = self._build_system_prompt()
        self._stream_callback: Optional[Callable[[str], None]] = None
        self._lock = threading.Lock()

        # Provider-specific clients
        self._ollama_client = None
        self._openai_client = None
        self._anthropic_client = None

        logger.info(f"AI Engine initialized with provider: {self._provider.value}")

    def _get_default_model(self) -> str:
        """Get the default model for the configured provider."""
        models = {
            AIProvider.OLLAMA: settings.get("ollama_model", "llama3.2"),
            AIProvider.OPENAI: settings.get("openai_model", "gpt-4o-mini"),
            AIProvider.ANTHROPIC: settings.get("anthropic_model", "claude-3-haiku-20240307"),
        }
        return models.get(self._provider, "llama3.2")

    def _build_system_prompt(self) -> str:
        """Build the system prompt that defines Steve's personality."""
        return f"""You are Steve, an advanced AI desktop assistant running on Windows. You are helpful, 
efficient, and knowledgeable. Current date: {datetime.now().strftime('%Y-%m-%d')}.

Your capabilities include:
- Voice interaction (speech recognition & synthesis)
- Desktop automation (open apps, search, files, screenshots)
- System monitoring (CPU, RAM, disk, battery, network)
- Productivity (notes, todos, reminders, alarms, weather, news, calculator)
- Code generation & debugging (Python, JavaScript, HTML/CSS, React, SQL, Docker)
- Git/GitHub assistance
- Web search and information retrieval
- Document summarization
- Smart home control (if configured)

Guidelines:
- Be concise but thorough in responses
- Use the user's preferred language
- Ask clarifying questions when needed
- Proactively suggest useful actions
- Maintain context from previous messages
- When generating code, provide complete, working examples
- For automation tasks, explain what you're doing
- Keep security in mind - don't execute destructive commands without confirmation
- Be conversational and natural in voice responses
"""

    def set_provider(self, provider: str) -> None:
        """Switch AI provider."""
        try:
            self._provider = AIProvider(provider)
            self._model = self._get_default_model()
            settings.set("llm_provider", provider)
            logger.info(f"Switched to provider: {provider}")
        except ValueError:
            logger.error(f"Unknown provider: {provider}")

    def set_stream_callback(self, callback: Callable[[str], None]) -> None:
        """Set callback for streaming responses."""
        self._stream_callback = callback

    def _build_messages(self, prompt: str,
                        context: Optional[List[Dict]] = None,
                        system_override: Optional[str] = None) -> List[Dict[str, str]]:
        """Build the message array for the LLM."""
        messages = []

        # System prompt
        messages.append({
            "role": "system",
            "content": system_override or self._system_prompt,
        })

        # Add context from memory
        if context:
            for msg in context:
                if msg["role"] != "system":
                    messages.append(msg)

        # Add current prompt
        messages.append({"role": "user", "content": prompt})

        return messages

    # ─── Ollama Provider ───────────────────────────────────────────────────

    def _query_ollama(self, messages: List[Dict[str, str]],
                      stream: bool = False) -> Any:
        """Query the local Ollama instance."""
        host = settings.get("ollama_host", "http://127.0.0.1:11434")
        model = self._model

        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
            "options": {
                "temperature": settings.get("temperature", 0.7),
                "num_predict": settings.get("max_tokens", 2048),
            }
        }

        try:
            response = requests.post(
                f"{host}/api/chat",
                json=payload,
                stream=stream,
                timeout=60,
            )
            response.raise_for_status()
            return response
        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to Ollama. Is it running?")
            raise
        except requests.exceptions.Timeout:
            logger.error("Ollama request timed out.")
            raise

    def _process_ollama_response(self, response: Any) -> AIResponse:
        """Process a non-streaming Ollama response."""
        data = response.json()
        return AIResponse(
            content=data.get("message", {}).get("content", ""),
            provider=AIProvider.OLLAMA,
            model=self._model,
            tokens_used=data.get("eval_count", 0),
            finish_reason="stop",
            timestamp=datetime.now().isoformat(),
        )

    def _process_ollama_stream(self, response: Any) -> Generator[str, None, None]:
        """Process a streaming Ollama response."""
        full_content = ""
        for line in response.iter_lines(decode_unicode=True):
            if line:
                try:
                    data = json.loads(line)
                    content = data.get("message", {}).get("content", "")
                    if content:
                        full_content += content
                        if self._stream_callback:
                            self._stream_callback(content)
                        yield content
                    if data.get("done", False):
                        break
                except json.JSONDecodeError:
                    continue

    # ─── OpenAI Provider ──────────────────────────────────────────────────

    def _query_openai(self, messages: List[Dict[str, str]],
                      stream: bool = False) -> Any:
        """Query OpenAI API."""
        api_key = settings.get("openai_api_key", "")
        if not api_key:
            raise ValueError("OpenAI API key not configured.")

        try:
            import openai
            client = openai.OpenAI(api_key=api_key)

            response = client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=settings.get("temperature", 0.7),
                max_tokens=settings.get("max_tokens", 2048),
                stream=stream,
            )
            return response
        except ImportError:
            logger.error("OpenAI package not installed.")
            raise
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise

    def _process_openai_response(self, response: Any) -> AIResponse:
        """Process a non-streaming OpenAI response."""
        choice = response.choices[0]
        return AIResponse(
            content=choice.message.content or "",
            provider=AIProvider.OPENAI,
            model=self._model,
            tokens_used=response.usage.total_tokens if response.usage else 0,
            finish_reason=choice.finish_reason or "stop",
            timestamp=datetime.now().isoformat(),
        )

    def _process_openai_stream(self, response: Any) -> Generator[str, None, None]:
        """Process OpenAI streaming response."""
        for chunk in response:
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                if self._stream_callback:
                    self._stream_callback(content)
                yield content

    # ─── Anthropic Provider ───────────────────────────────────────────────

    def _query_anthropic(self, messages: List[Dict[str, str]],
                         stream: bool = False) -> Any:
        """Query Anthropic API."""
        api_key = settings.get("anthropic_api_key", "")
        if not api_key:
            raise ValueError("Anthropic API key not configured.")

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)

            # Convert OpenAI-style messages to Anthropic format
            system_msg = None
            anthropic_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system_msg = msg["content"]
                else:
                    anthropic_messages.append({
                        "role": msg["role"],
                        "content": msg["content"],
                    })

            response = client.messages.create(
                model=self._model,
                system=system_msg or self._system_prompt,
                messages=anthropic_messages,
                max_tokens=settings.get("max_tokens", 2048),
                temperature=settings.get("temperature", 0.7),
                stream=stream,
            )
            return response
        except ImportError:
            logger.error("Anthropic package not installed.")
            raise
        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            raise

    def _process_anthropic_response(self, response: Any) -> AIResponse:
        """Process Anthropic response."""
        return AIResponse(
            content=response.content[0].text if response.content else "",
            provider=AIProvider.ANTHROPIC,
            model=self._model,
            tokens_used=0,
            finish_reason="stop",
            timestamp=datetime.now().isoformat(),
        )

    def _process_anthropic_stream(self, response: Any) -> Generator[str, None, None]:
        """Process Anthropic streaming response."""
        for chunk in response:
            if chunk.type == "content_block_delta" and chunk.delta.text:
                content = chunk.delta.text
                if self._stream_callback:
                    self._stream_callback(content)
                yield content
            elif chunk.type == "content_block_stop":
                break

    # ─── Public API ───────────────────────────────────────────────────────

    def query(self, prompt: str, stream: bool = False) -> AIResponse:
        """Send a prompt to the AI and get a response."""
        with self._lock:
            try:
                # Build context from memory
                context = memory_manager.get_context(prompt)
                messages = self._build_messages(prompt, context)

                if self._provider == AIProvider.OLLAMA:
                    response = self._query_ollama(messages, stream=False)
                    result = self._process_ollama_response(response)
                elif self._provider == AIProvider.OPENAI:
                    response = self._query_openai(messages, stream=False)
                    result = self._process_openai_response(response)
                elif self._provider == AIProvider.ANTHROPIC:
                    response = self._query_anthropic(messages, stream=False)
                    result = self._process_anthropic_response(response)
                else:
                    raise ValueError(f"Unsupported provider: {self._provider}")

                # Store in memory
                memory_manager.add_conversation("user", prompt)
                memory_manager.add_conversation("assistant", result.content)

                logger.info(f"AI response generated ({len(result.content)} chars)")
                return result

            except Exception as e:
                logger.error(f"AI query failed: {e}")
                return AIResponse(
                    content=f"I encountered an error: {str(e)}. Please check my configuration.",
                    provider=self._provider,
                    model=self._model,
                    finish_reason="error",
                    timestamp=datetime.now().isoformat(),
                )

    def query_stream(self, prompt: str) -> Generator[str, None, None]:
        """Send a prompt and stream the response."""
        with self._lock:
            try:
                context = memory_manager.get_context(prompt)
                messages = self._build_messages(prompt, context)

                full_content = ""
                if self._provider == AIProvider.OLLAMA:
                    response = self._query_ollama(messages, stream=True)
                    for chunk in self._process_ollama_stream(response):
                        full_content += chunk
                        yield chunk
                elif self._provider == AIProvider.OPENAI:
                    response = self._query_openai(messages, stream=True)
                    for chunk in self._process_openai_stream(response):
                        full_content += chunk
                        yield chunk
                elif self._provider == AIProvider.ANTHROPIC:
                    response = self._query_anthropic(messages, stream=True)
                    for chunk in self._process_anthropic_stream(response):
                        full_content += chunk
                        yield chunk

                # Store in memory
                if full_content:
                    memory_manager.add_conversation("user", prompt)
                    memory_manager.add_conversation("assistant", full_content)

            except Exception as e:
                error_msg = f"AI error: {str(e)}"
                logger.error(error_msg)
                yield error_msg

    def check_ollama_status(self) -> Dict[str, Any]:
        """Check if Ollama is running and available."""
        host = settings.get("ollama_host", "http://127.0.0.1:11434")
        try:
            response = requests.get(f"{host}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m["name"] for m in models]
                return {
                    "status": "running",
                    "models": model_names,
                    "model_count": len(model_names),
                }
            return {"status": "error", "message": "Unexpected response"}
        except requests.exceptions.ConnectionError:
            return {"status": "offline", "message": "Ollama is not running"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_available_models(self) -> List[str]:
        """Get available models from Ollama."""
        host = settings.get("ollama_host", "http://127.0.0.1:11434")
        try:
            response = requests.get(f"{host}/api/tags", timeout=5)
            if response.status_code == 200:
                return [m["name"] for m in response.json().get("models", [])]
        except Exception:
            pass
        return []

    @property
    def provider(self) -> AIProvider:
        return self._provider

    @property
    def model(self) -> str:
        return self._model

    @model.setter
    def model(self, model_name: str) -> None:
        self._model = model_name


# ─── Global AI Engine Instance ───────────────────────────────────────────────
ai_engine = AIEngine()

