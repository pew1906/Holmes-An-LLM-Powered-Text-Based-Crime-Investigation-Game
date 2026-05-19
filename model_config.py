"""
Centralized model configuration.
- Rotates between GROQ_API_KEY and groq-api_key_backup automatically
- Retries on rate limits with correct wait times
- Falls back across models before switching keys
"""

import os
import time
import json
import re
from groq import Groq

TOOL_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
]

MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "gemma2-9b-it",
    "mixtral-8x7b-32768",
]

LIGHT_MODEL = "llama-3.1-8b-instant"

# Rate limit tracking: keyed by (key_index, model) -> expiry timestamp
_rate_limited = {}


def _get_api_keys():
    """Return list of available API keys in priority order."""
    keys = []
    primary = os.getenv("GROQ_API_KEY")
    backup  = os.getenv("groq-api_key_backup")
    if primary: keys.append(primary)
    if backup:  keys.append(backup)
    if not keys:
        raise ValueError("No Groq API keys found. Set GROQ_API_KEY in your .env")
    return keys


def _is_rate_limited(key_idx, model):
    key = (key_idx, model)
    if key in _rate_limited:
        if time.time() < _rate_limited[key]:
            return True
        del _rate_limited[key]
    return False


def _parse_wait(error_str):
    m = re.search(r'try again in (\d+)m([\d.]+)s', error_str)
    if m:
        return int(m.group(1)) * 60 + float(m.group(2))
    m = re.search(r'try again in ([\d.]+)s', error_str)
    if m:
        return float(m.group(1))
    return 30


def _mark_rate_limited(key_idx, model, error_str):
    wait = _parse_wait(error_str)
    _rate_limited[(key_idx, model)] = time.time() + wait + 2
    print(f"⏳ Key {key_idx+1} / {model} rate-limited for {wait:.0f}s")
    return wait


def _is_daily_limit(error_str):
    """Distinguish daily limit (TPD) from per-minute limit (TPM)."""
    return "per day" in error_str.lower() or "tpd" in error_str.lower()


# ── Core retry logic ───────────────────────────────────────────────────────────

def _try_keys_and_models(make_request_fn, models):
    """
    Try every combination of (key, model). 
    - On TPM rate limit: wait the required time, retry same key+model
    - On TPD (daily) rate limit: immediately move to next key
    - On other error: move to next model
    """
    keys = _get_api_keys()

    for key_idx, api_key in enumerate(keys):
        client = Groq(api_key=api_key)
        for model in models:
            if _is_rate_limited(key_idx, model):
                continue

            # Try this key+model up to 5 times for TPM limits
            for attempt in range(5):
                try:
                    result = make_request_fn(client, model)
                    print(f"✅ Success — Key {key_idx+1}, {model}")
                    return result

                except Exception as e:
                    error_str = str(e)
                    is_rate = "rate_limit" in error_str.lower() or "429" in error_str

                    if is_rate and _is_daily_limit(error_str):
                        # Daily limit — no point retrying this key
                        _mark_rate_limited(key_idx, model, error_str)
                        print(f"📵 Key {key_idx+1} daily limit hit, switching key...")
                        break  # break attempt loop, try next key

                    elif is_rate:
                        # Per-minute limit — wait and retry
                        wait = _mark_rate_limited(key_idx, model, error_str)
                        if attempt < 4:
                            print(f"⏳ Waiting {wait:.0f}s then retrying...")
                            time.sleep(wait + 2)
                            # Clear the rate limit since we waited
                            _rate_limited.pop((key_idx, model), None)
                        else:
                            break  # move to next model
                    else:
                        print(f"⚠️ Error with Key {key_idx+1} / {model}: {e}")
                        break  # non-rate error, try next model

    print("❌ All keys and models exhausted")
    return None


# ── Public API ─────────────────────────────────────────────────────────────────

def query_with_tools(system_prompt, func_schema, model=None, max_tokens=2048):
    """Tool-calling query — used for timeline generation."""
    models = TOOL_MODELS if model is None else ([model] + [m for m in TOOL_MODELS if m != model])

    def make_request(client, m):
        response = client.chat.completions.create(
            model=m,
            messages=[{"role": "system", "content": system_prompt}],
            max_tokens=max_tokens,
            tools=[{"type": "function", "function": func_schema[0]}],
            tool_choice={"type": "function", "function": {"name": func_schema[0]["name"]}},
        )
        return response.choices[0].message.tool_calls[0].function.arguments

    return _try_keys_and_models(make_request, models)


def query_structured(system_prompt, user_prompt, func_schema, max_tokens=4096, temperature=0.85):
    """Structured tool-calling query — used for story/shared-events setup."""
    def make_request(client, m):
        chat = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt}
            ],
            model=m,
            max_tokens=max_tokens,
            temperature=temperature,
            tools=[{"type": "function", "function": func_schema[0]}],
            tool_choice={"type": "function", "function": {"name": func_schema[0]["name"]}}
        )
        return json.loads(chat.choices[0].message.tool_calls[0].function.arguments)

    return _try_keys_and_models(make_request, TOOL_MODELS)


def query_text(system_prompt, messages_or_prompt, model=None, max_tokens=500, temperature=0.75):
    """Plain text query — used for conversations and suspect accounts."""
    models = MODELS if model is None else ([model] + [m for m in MODELS if m != model])

    if isinstance(messages_or_prompt, str):
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": messages_or_prompt})
    elif isinstance(messages_or_prompt, list):
        messages = messages_or_prompt
    else:
        messages = [{"role": "user", "content": str(messages_or_prompt)}]

    def make_request(client, m):
        response = client.chat.completions.create(
            model=m,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return response.choices[0].message.content.strip()

    return _try_keys_and_models(make_request, models)


def get_available_model(prefer_light=False, tool_only=False):
    pool = TOOL_MODELS if tool_only else MODELS
    if prefer_light and not _is_rate_limited(0, LIGHT_MODEL):
        return LIGHT_MODEL
    for model in pool:
        if not _is_rate_limited(0, model):
            return model
    return pool[0]