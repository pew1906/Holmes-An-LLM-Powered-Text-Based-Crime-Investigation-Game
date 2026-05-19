"""
Writes narrative accounts for each suspect.
Uses a SINGLE API call per suspect (was 10 calls per suspect = 40 total).
"""

import os
from model_config import query_text
from prompt_templates.generate_perspective import generate_perspective_template
from .assemble_suspect_context import assemble_suspect_context


def get_narrative_header(plot, suspect_id):
    suspect = plot.suspects[suspect_id]
    out  = f"Suspect name: {suspect.name}\n"
    out += f"Suspect bio: {suspect.bio}\n"
    out += f"Suspect tags: {suspect.tags}\n"
    out += f"Suspect victim connection: {suspect.victim_connection}\n"
    out += f"Guilty?: {suspect.guilty}\n"
    out += f"Suspect ID: {suspect.id}\n"
    return out


def write_suspect_account(plot, suspect_id, accounts_path):
    suspect              = plot.suspects[suspect_id]
    suspect_account_path = f"{accounts_path}/suspect_{suspect_id + 1}"
    suspect_context      = assemble_suspect_context(plot, suspect_id)

    suspect.memory_path = suspect_account_path

    print(f"✍️ Writing account for suspect {suspect_id + 1}: {suspect.name}")

    # Build the full timeline context in one block
    timeline_lines = []
    for i, timestamp in enumerate(plot.timeline):
        action = timestamp.suspect_actions[suspect_id]
        entry = f"{i+1}. [{timestamp.time}] {action}"

        shared = plot.shared_interactions[i]
        if shared.interaction_content is not None:
            if suspect.name in (shared.suspect_a, shared.suspect_b):
                # Include a short snippet of the shared interaction
                snippet = shared.interaction_content[:180].replace('\n', ' ')
                entry += f" (Interaction: {snippet}...)"

        timeline_lines.append(entry)

    timeline_block = "\n".join(timeline_lines)

    prompt = f"""Write a first-person memory narrative for a murder mystery suspect.

CHARACTER CONTEXT:
{suspect_context}

TIMELINE — 10 moments to write about:
{timeline_block}

Write a vivid 2-3 sentence memory entry for EACH of the 10 timeline moments.
Format EXACTLY as (repeat for all 10):

TIME: [time from timeline]
[2-3 sentence first-person memory narrative]

All 10 entries must appear in order. Be concise but atmospheric."""

    result = query_text(
        system_prompt=generate_perspective_template,
        messages_or_prompt=prompt,
        max_tokens=2000,
        temperature=0.45,
    )

    with open(suspect_account_path, "w") as f:
        f.write(get_narrative_header(plot, suspect_id))
        f.write("\nTIMELINE:\n\n")

        if result:
            f.write(result)
        else:
            # Fallback: write basic entries from the timeline directly
            for timestamp in plot.timeline:
                action = timestamp.suspect_actions[suspect_id]
                f.write(f"\n\nTIME: {timestamp.time}\n")
                f.write(f"[Memory unavailable: {action}]")

    print(f"✅ Account done: {suspect.name}")