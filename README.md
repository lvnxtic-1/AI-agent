# ⚡ Steve AI Assistant

An advanced, modular, production-quality Windows desktop AI assistant built with Python. Features voice interaction, desktop automation, system monitoring, AI-powered chat, and a modern Jarvis-style GUI.

> **Inspired by Jarvis** — Steve is your intelligent desktop companion that works offline where possible and keeps your data private.

---

## ✨ Features

### 🎤 Voice
- Wake word: "Hey Steve"
- Offline speech-to-text (Faster-Whisper)
- Text-to-speech (pyttsx3)
- Continuous listening mode
- Voice confirmation

### 🤖 AI & Intelligence
- Local LLM via Ollama (Llama 3.2, Mistral, etc.)
- Cloud LLM support (OpenAI, Anthropic)
- Chat memory & context awareness
- Code generation, explanation, debugging
- Document summarization

### 🖥️ Desktop Automation
- Open applications, folders, websites
- Google & YouTube search
- File search
- Screenshots
- Clipboard management
- System volume control
- Lock, shutdown, restart

### 📊 System Monitoring
- CPU usage & frequency
- RAM usage
- Disk usage
- Battery percentage & status
- Wi-Fi status & signal
- Network I/O
- System uptime

### 📝 Productivity
- Notes (create, read, delete)
- Todo list with priorities
- Reminders & alarms
- Calculator
- Weather (requires API key)
- News headlines (requires API key)

### 👨‍💻 Developer Mode
- Git assistant
- Python helper
- HTML/CSS/JavaScript generator
- SQL helper
- Docker helper

### 🎨 Modern GUI
- CustomTkinter dark theme
- Animated microphone with waveform
- AI thinking animation
- Chat interface with message bubbles
- System monitor cards
- Weather & calendar widgets
- Sidebar navigation
- Settings panel
- Plugin manager

### 🔒 Security
- Encrypted local storage
- User preferences management
- Optional face recognition

---

## 📋 Requirements

### System Requirements
- **OS:** Windows 10/11 (primary), macOS/Linux (limited)
- **Python:** 3.10 - 3.13
- **RAM:** Minimum 4GB (8GB+ recommended for local LLM)
- **Disk:** 2GB+ free space (for models)

### Python Packages
See [requirements.txt](requirements.txt) for full list. Key dependencies:
- `customtkinter` — Modern UI toolkit
- `SpeechRecognition` & `faster-whisper` — Speech-to-text
- `pyttsx3` — Text-to-speech
- `psutil` — System monitoring
- `pyautogui` — Desktop automation
- `langchain` — AI/LLM integration
- `chromadb` — Vector memory storage
- `opencv-python` — Camera & vision
- `requests` — HTTP client

### Optional
- **Ollama** — For local LLM inference (recommended)
- **face_recognition** — For face authentication

---

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/yourusername/steve-ai-assistant.git
cd steve-ai-assistant
```

### 2. Create Virtual Environment
```bash
python -m venv venv
.\venv\Scripts\activate   # Windows
source venv/bin/activate  # macOS/Linux
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Install Ollama (Recommended for Local AI)
Download from [ollama.ai](https://ollama.ai/) and pull a model:
```bash
ollama pull llama3.2
```

### 5. Run Steve
```bash
# With GUI (default)
python main.py

# Headless mode (voice/text only)
python main.py --headless

# Debug mode
python main.py --debug
```

---

## 🎮 Usage

### Voice Commands
1. Say **"Hey Steve"** to wake the assistant
2. Speak your command (e.g., "open Chrome", "what's my CPU usage?")
3. Steve will process and respond

### Text Commands
Type commands in the GUI chat input or in the terminal (headless mode):

| Category | Examples |
|----------|----------|
| **Greetings** | "Hello", "Hi", "Good morning" |
| **System** | "CPU usage", "How much RAM?", "Battery status", "WiFi status" |
| **Apps** | "Open Chrome", "Launch VS Code", "Open calculator" |
| **Web** | "Search Google for Python", "Open youtube.com", "Search YouTube for music" |
| **Files** | "Find file report.pdf", "Take screenshot" |
| **Productivity** | "Add note Buy groceries", "Create todo Finish project", "Set reminder" |
| **AI** | "Explain how neural networks work", "Write a Python function", "Debug this code" |
| **Developer** | "Git status", "Python help pip install", "SQL query JOIN tables" |
| **Control** | "Lock screen", "Shutdown", "Volume 50", "Mute" |

---

## 📁 Project Structure

```
Steve/
├── main.py                 # Entry point
├── config.py               # Configuration manager
├── requirements.txt        # Dependencies
│
├── assistant/
│   ├── __init__.py
│   ├── speech.py           # Text-to-speech engine
│   ├── listen.py           # Speech-to-text / listener
│   ├── wakeword.py         # Wake word detection
│   ├── ai.py               # AI/LLM integration
│   ├── commands.py         # Command parser & dispatcher
│   ├── automation.py       # Desktop automation
│   ├── system_monitor.py   # System resource monitoring
│   ├── memory.py           # Short & long-term memory
│   ├── database.py         # SQLite database
│   ├── vision.py           # Camera & face recognition
│   ├── plugins.py          # Plugin system
│   └── plugins/            # Plugin directory
│       ├── __init__.py
│       └── example_plugin.py
│
├── gui/
│   ├── __init__.py
│   └── app.py              # GUI application
│
├── assets/                 # Icons, images, etc.
├── data/                   # User data, database, settings
└── logs/                   # Application logs
```

---

## 🏗️ Architecture

Steve follows a modular, object-oriented architecture with SOLID principles:

- **Separation of Concerns**: Each module has a single responsibility
- **Dependency Injection**: Modules communicate through well-defined interfaces
- **Event-Driven**: Voice, UI, and system events flow through callback chains
- **Pluggable**: Extend functionality through the plugin system
- **Offline-First**: Core features work without internet
- **Encrypted Storage**: Sensitive data is encrypted at rest

```
User Input
    │
    ▼
┌─────────────┐
│  Commands   │──► Intent Recognition
│  Processor  │──► Parameter Extraction
└──────┬──────┘
       │
       ▼
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│ Automation  │    │  AI Engine   │    │   Memory    │
│ (Desktop)   │    │ (LLM/Chat)   │    │ (Short/Long)│
└─────────────┘    └──────────────┘    └─────────────┘
       │                    │                  │
       ▼                    ▼                  ▼
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│  Database   │    │  Speech I/O  │    │  Plugins    │
│  (SQLite)   │    │ (STT/TTS)    │    │ (Extendable)│
└─────────────┘    └──────────────┘    └─────────────┘
```

---

## 🔧 Configuration

Settings are stored in `data/settings.json`. Key settings:

| Key | Default | Description |
|-----|---------|-------------|
| `wake_word` | "hey steve" | Wake word phrase |
| `stt_engine` | "whisper" | Speech-to-text engine |
| `tts_rate` | 180 | Speech rate (words/min) |
| `llm_provider` | "ollama" | AI provider |
| `ollama_model` | "llama3.2" | Local LLM model |
| `temperature` | 0.7 | AI response creativity |
| `memory_enabled` | true | Enable memory |
| `continuous_listening` | false | Always-on listening |

---

## 🧪 Testing

```bash
# Run module tests
python -m pytest tests/

# Test individual modules
python -c "from assistant.database import db; print(db.get_stats())"
python -c "from assistant.automation import automation; automation.open_application('notepad')"
```

---

## 📦 Building Executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --icon=assets/icon.ico main.py
```

---

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Follow the code style (type hints, docstrings, logging)
4. Test your changes
5. Submit a Pull Request

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- Ollama for local LLM inference
- CustomTkinter for the modern UI
- Faster-Whisper for offline speech recognition
- All open-source contributors

---
Website :https://yard-hand-73479759.figma.site/#architecture

<div align="center">
Made with ❤️ by the Steve Team
</div>

