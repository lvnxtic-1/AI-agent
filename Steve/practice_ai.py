"""
Steve AI Practice Script
========================
Use this to practice interacting with Steve's AI engine directly.
"""

import sys
import os
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings, logger
from assistant.ai import ai_engine


def main():
    print("=" * 60)
    print("  STEVE AI PRACTICE MODE")
    print("=" * 60)
    print()

    # Check Ollama status
    print("🔍 Checking AI engine status...")
    status = ai_engine.check_ollama_status()
    print(f"   Provider: {ai_engine.provider.value}")
    print(f"   Model: {ai_engine.model}")
    print(f"   Status: {status.get('status', 'unknown')}")
    if status.get('models'):
        print(f"   Available models: {', '.join(status['models'])}")
    if status.get('message'):
        print(f"   Message: {status['message']}")
    print()

    if status.get('status') != 'running':
        print("⚠️  Ollama is not running. Responses will show errors.")
        print("   To install Ollama: https://ollama.ai/")
        print("   Then: ollama pull llama3.2")
        print()

    print("💬 Type your questions below. Type 'exit' to quit.")
    print()

    while True:
        try:
            prompt = input("You: ").strip()
            if prompt.lower() in ('exit', 'quit', 'bye'):
                print("Steve: Goodbye! Happy practicing! 👋")
                break
            if not prompt:
                continue

            print("Steve: ", end="", flush=True)
            response = ai_engine.query(prompt)
            print(response.content)
            print()

        except KeyboardInterrupt:
            print("\nSteve: Goodbye! 👋")
            break
        except Exception as e:
            print(f"\n⚠️ Error: {e}\n")


if __name__ == "__main__":
    main()

