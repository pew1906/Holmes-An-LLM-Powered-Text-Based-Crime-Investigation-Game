import os
import json
from model_config import query_structured, query_text


# ---------------- GROQ - STRUCTURED (tool use) ---------------- #
def query_groq_structured(prompt):
    """
    Uses Groq with tool/function calling to return structured JSON output.
    Uses centralized model config with automatic fallback.
    """
    from prompt_templates.story_init import author_template
    from LLM_functions.set_up_story import set_up_story_func

    return query_structured(
        system_prompt=author_template,
        user_prompt=prompt,
        func_schema=set_up_story_func
    )


# ---------------- GROQ - PLAIN TEXT ---------------- #
def query_groq(prompt, system_prompt=None):
    """
    Uses Groq for plain text generation (no tool use).
    Uses centralized model config with automatic fallback.
    """
    return query_text(
        system_prompt=system_prompt or "",
        messages_or_prompt=prompt
    )


# ---------------- MAIN ENTRY ---------------- #
def generate_text(prompt):
    print("⚡ Querying Groq...")
    return query_groq(prompt)