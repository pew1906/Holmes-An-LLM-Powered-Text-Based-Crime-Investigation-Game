"""
SuspectAgent — Groq + local embeddings. No OpenAI or LangChain.

Uses llama-3.1-8b-instant (fast, token-efficient) with automatic
retry + backoff on rate limit errors.

Dependencies:
    pip install groq chromadb sentence-transformers
"""

import os
import time
import re
from groq import Groq, RateLimitError
from sentence_transformers import SentenceTransformer
import chromadb
from model_config import get_available_model, _mark_rate_limited, _is_rate_limited, MODELS

# Embedding settings
EMBED_MODEL   = "all-MiniLM-L6-v2"
CHUNK_SIZE    = 1000
CHUNK_OVERLAP = 200
MAX_RETRIES   = 4
RETRY_DELAY   = 16   # seconds between retries on rate limit

# Shared embedding model — loaded once for all agents
_embedder = None

def get_embedder():
    global _embedder
    if _embedder is None:
        print("🔍 Loading embedding model (first run only)...")
        _embedder = SentenceTransformer(EMBED_MODEL)
    return _embedder


def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


class SuspectAgent:
    def __init__(self, plot, i):
        self.suspect      = plot.suspects[i]
        self.memory_path  = self.suspect.memory_path
        self.chat_history = []
        self.client       = Groq(api_key=os.getenv("GROQ_API_KEY"))

        print(f"SUSPECT: {self.suspect.name}")
        print(f"MEMORY PATH: {self.memory_path}")

        # Load suspect memory file (use errors='replace' to tolerate old saves
        # written with Windows-1252 special chars like em-dashes, smart quotes)
        with open(self.memory_path, encoding="utf-8", errors="replace") as f:
            memory_stream = f.read()

        # Embed into local ChromaDB
        embedder = get_embedder()
        chunks   = split_text(memory_stream)

        chroma_client   = chromadb.Client()
        collection_name = f"suspect_{i}_{self.suspect.name.replace(' ', '_')}"
        # Use get_or_create so reloading a save doesn't crash with 'already exists'
        self.collection = chroma_client.get_or_create_collection(collection_name)
        # Clear any stale chunks from a previous load, then re-add fresh ones
        try:
            existing_ids = self.collection.get()["ids"]
            if existing_ids:
                self.collection.delete(ids=existing_ids)
        except Exception:
            pass
        embeddings      = embedder.encode(chunks).tolist()
        self.collection.add(
            documents=chunks,
            embeddings=embeddings,
            ids=[f"chunk_{j}" for j in range(len(chunks))]
        )

        # System prompt
        case_summary = plot.get_this_suspect_summary(i)
        self.system_prompt = (
            "You are a suspect in a murder case, currently being questioned by the lead detective.\n\n"
            f"CASE DETAILS:\n{case_summary}\n\n"
        )

        if self.suspect.guilty:
            self.system_prompt += (
                "You ARE the murderer. Do not let the detective know. "
                "When questions touch on the murder, become visibly anxious and start to stutter. "
                "Deflect or give evasive answers.\n\n"
            )
        else:
            self.system_prompt += (
                "You are INNOCENT. If wrongly accused, become anxious and stutter out of indignation.\n\n"
            )

        self.system_prompt += (
            "Speak naturally as your character. Embody their personality without listing traits. "
            "Give one focused response per question. Keep it under 150 words.\n\n"
            "You will receive relevant memories — use them to inform your answer "
            "but NEVER quote them directly. They are your internal thoughts."
        )

    def _retrieve_memories(self, query, top_k=3):
        embedder  = get_embedder()
        query_emb = embedder.encode([query]).tolist()
        results   = self.collection.query(query_embeddings=query_emb, n_results=top_k)
        docs      = results.get("documents", [[]])[0]
        return "\n\n---\n\n".join(docs)

    def get_suspect_response(self, user_message):
        memories = self._retrieve_memories(user_message)

        augmented = (
            f"[YOUR MEMORIES — internal thoughts only, do not quote]:\n{memories}\n\n"
            f"Detective: {user_message}\n"
            f"Your response (under 150 words):"
        )

        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend(self.chat_history[-8:])   # last 4 exchanges
        messages.append({"role": "user", "content": augmented})

        # Retry loop with friendly backoff
        for attempt in range(MAX_RETRIES):
            model = get_available_model(prefer_light=True)
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.75,
                    max_tokens=200,
                )
                reply = response.choices[0].message.content.strip()

                # Store clean history (no memory blob)
                self.chat_history.append({"role": "user",      "content": f"Detective: {user_message}"})
                self.chat_history.append({"role": "assistant", "content": reply})
                return reply

            except RateLimitError as e:
                error_str = str(e)
                _mark_rate_limited(model, error_str)
                
                if attempt < MAX_RETRIES - 1:
                    # Try with next available model
                    next_model = get_available_model(prefer_light=True)
                    if next_model != model:
                        print(f"🔄 Switching from {model} to {next_model}")
                        continue
                    # Same model, need to wait
                    wait = RETRY_DELAY
                    try:
                        match = re.search(r'try again in ([\d.]+)s', error_str)
                        if match:
                            wait = min(float(match.group(1)) + 2, 60)
                    except Exception:
                        pass
                    print(f"⏳ Rate limit hit. Waiting {wait:.0f}s before retry {attempt + 2}/{MAX_RETRIES}...")
                    time.sleep(wait)
                else:
                    return (
                        "I... I need a moment. "
                        "The detective's questions are coming too fast. "
                        "Please give me a moment to collect my thoughts..."
                    )

            except Exception as e:
                print(f"⚠️ Groq error: {e}")
                return "I... I'm sorry. I can't think straight right now. Can we continue in a moment?"