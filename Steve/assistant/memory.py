"""
Steve AI Assistant – Memory Module
===================================
Manages both short-term (conversation context) and long-term memory
(embeddings stored in ChromaDB for semantic retrieval).
"""

import json
import hashlib
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path

from config import settings, logger, PATHS, cipher

# Try to import ChromaDB (optional)
try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB not available. Long-term semantic memory disabled.")

# Try to import sentence-transformers (optional)
try:
    from sentence_transformers import SentenceTransformer
    EMBEDDINGS_AVAILABLE = True
except ImportError:
    EMBEDDINGS_AVAILABLE = False
    logger.warning("Sentence-transformers not available. Using simple embeddings.")


class ShortTermMemory:
    """Manages recent conversation context / working memory."""

    def __init__(self, max_size: int = 50):
        self._max_size = max_size
        self._messages: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

    def add(self, role: str, content: str, metadata: Optional[Dict] = None) -> None:
        """Add a message to short-term memory."""
        with self._lock:
            self._messages.append({
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat(),
                "metadata": metadata or {},
            })
            # Trim if exceeds max size
            if len(self._messages) > self._max_size:
                self._messages = self._messages[-self._max_size:]

    def get_context(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get recent conversation context."""
        with self._lock:
            context = self._messages
            if limit:
                context = context[-limit:]
            # Return in format suitable for LLM
            return [
                {"role": msg["role"], "content": msg["content"]}
                for msg in context
            ]

    def get_last_user_message(self) -> Optional[str]:
        """Get the last user message."""
        with self._lock:
            for msg in reversed(self._messages):
                if msg["role"] == "user":
                    return msg["content"]
            return None

    def get_last_assistant_message(self) -> Optional[str]:
        """Get the last assistant response."""
        with self._lock:
            for msg in reversed(self._messages):
                if msg["role"] == "assistant":
                    return msg["content"]
            return None

    def clear(self) -> None:
        """Clear short-term memory."""
        with self._lock:
            self._messages.clear()
            logger.info("Short-term memory cleared.")

    @property
    def size(self) -> int:
        """Get current memory size."""
        with self._lock:
            return len(self._messages)

    @property
    def is_full(self) -> bool:
        """Check if memory is at capacity."""
        with self._lock:
            return len(self._messages) >= self._max_size


class LongTermMemory:
    """Semantic memory using ChromaDB for vector storage and retrieval."""

    def __init__(self):
        self._client = None
        self._collection = None
        self._embedder = None
        self._initialized = False
        self._initialize()

    def _initialize(self) -> None:
        """Initialize ChromaDB and embeddings."""
        if not settings.get("memory_enabled", True):
            logger.info("Long-term memory is disabled.")
            return

        try:
            # Initialize embeddings
            if EMBEDDINGS_AVAILABLE:
                self._embedder = SentenceTransformer(
                    "all-MiniLM-L6-v2", device="cpu"
                )
                logger.info("SentenceTransformer model loaded.")

            # Initialize ChromaDB
            if CHROMA_AVAILABLE:
                persist_dir = str(PATHS["data"] / "chromadb")
                self._client = chromadb.PersistentClient(
                    path=persist_dir,
                    settings=ChromaSettings(anonymized_telemetry=False),
                )
                self._collection = self._client.get_or_create_collection(
                    name="steve_memories",
                    metadata={"hnsw:space": "cosine"},
                )
                logger.info(f"ChromaDB initialized at {persist_dir}")

            self._initialized = True

        except Exception as e:
            logger.error(f"Failed to initialize long-term memory: {e}")

    def _get_embedding(self, text: str) -> List[float]:
        """Get embedding vector for text."""
        if self._embedder:
            return self._embedder.encode(text).tolist()
        # Simple fallback: hash-based vector (not semantic but functional)
        hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)
        return [float((hash_val >> i) & 1) for i in range(384)]

    def store(self, text: str, metadata: Optional[Dict] = None,
              namespace: str = "general") -> str:
        """Store text in long-term memory with embedding."""
        if not self._initialized or not self._collection:
            logger.warning("Memory not available.")
            return ""

        try:
            doc_id = hashlib.sha256(
                f"{text}{datetime.now().isoformat()}".encode()
            ).hexdigest()[:16]

            embedding = self._get_embedding(text)
            meta = {
                "text": text[:200],
                "timestamp": datetime.now().isoformat(),
                "namespace": namespace,
                **(metadata or {}),
            }

            self._collection.add(
                documents=[text],
                embeddings=[embedding],
                metadatas=[meta],
                ids=[doc_id],
            )
            logger.debug(f"Stored memory: {doc_id}")
            return doc_id

        except Exception as e:
            logger.error(f"Failed to store memory: {e}")
            return ""

    def search(self, query: str, n_results: int = 5,
               namespace: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search memories semantically."""
        if not self._initialized or not self._collection:
            return []

        try:
            query_embedding = self._get_embedding(query)
            where = None
            if namespace:
                where = {"namespace": namespace}

            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where,
            )

            memories = []
            if results["documents"]:
                for i, doc in enumerate(results["documents"][0]):
                    memories.append({
                        "text": doc,
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "distance": results["distances"][0][i] if results["distances"] else 0,
                    })

            return memories

        except Exception as e:
            logger.error(f"Memory search failed: {e}")
            return []

    def get_relevant_context(self, query: str, max_results: int = 3) -> str:
        """Get relevant context as a formatted string for the LLM."""
        memories = self.search(query, n_results=max_results)
        if not memories:
            return ""

        context_parts = []
        for mem in memories:
            context_parts.append(f"[Memory: {mem['text']}]")
        return "\n".join(context_parts)

    def delete_old_memories(self, days: int = 30) -> int:
        """Delete memories older than specified days."""
        if not self._initialized or not self._collection:
            return 0

        try:
            cutoff = (datetime.now() - timedelta(days=days)).isoformat()
            self._collection.delete(
                where={"timestamp": {"$lt": cutoff}}
            )
            logger.info(f"Deleted memories older than {days} days.")
            return 0
        except Exception as e:
            logger.error(f"Failed to delete old memories: {e}")
            return 0

    def count(self) -> int:
        """Get the number of stored memories."""
        if not self._initialized or not self._collection:
            return 0
        try:
            return self._collection.count()
        except Exception:
            return 0

    def clear(self) -> None:
        """Clear all long-term memories."""
        if not self._initialized or not self._client:
            return
        try:
            self._client.delete_collection("steve_memories")
            self._collection = self._client.create_collection(
                name="steve_memories",
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("Long-term memory cleared.")
        except Exception as e:
            logger.error(f"Failed to clear memory: {e}")


class MemoryManager:
    """Unified memory manager combining short-term and long-term memory."""

    def __init__(self):
        self.short_term = ShortTermMemory(
            max_size=settings.get("context_window", 10) * 5
        )
        self.long_term = LongTermMemory()

    def add_conversation(self, role: str, content: str) -> None:
        """Add a conversation message to both memory systems."""
        # Short-term memory
        self.short_term.add(role, content)

        # Long-term memory (only store important user messages)
        if role == "user" and len(content) > 20:
            self.long_term.store(
                content,
                metadata={"role": role},
                namespace="conversation",
            )

    def get_context(self, query: str = "") -> List[Dict[str, Any]]:
        """Get combined context from both memory systems."""
        # Get short-term context
        context = self.short_term.get_context()

        # Enhance with long-term semantic memory if query provided
        if query:
            relevant = self.long_term.get_relevant_context(query)
            if relevant:
                context.append({
                    "role": "system",
                    "content": f"Relevant memories:\n{relevant}",
                })

        return context

    def clear(self) -> None:
        """Clear all memory."""
        self.short_term.clear()
        if settings.get("memory_encryption", True):
            # With encryption, we'd re-encrypt here
            pass

    @property
    def stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        return {
            "short_term_size": self.short_term.size,
            "long_term_count": self.long_term.count(),
            "short_term_max": self.short_term._max_size,
        }


# ─── Global Memory Manager Instance ──────────────────────────────────────────
memory_manager = MemoryManager()

