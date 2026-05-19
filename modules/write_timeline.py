import os
import re
import json
from model_config import query_text
from story_elements.timestamp import Timestamp


def get_fallback_timestamp(i):
    time_val = f"{8+(i-1)//4:02d}:{((i-1)%4)*15:02d} AM"
    return json.dumps({
        "time": time_val,
        "suspect_1_action": "[Memory unavailable due to generation constraints]",
        "suspect_2_action": "[Memory unavailable due to generation constraints]",
        "suspect_3_action": "[Memory unavailable due to generation constraints]",
        "suspect_4_action": "[Memory unavailable due to generation constraints]"
    })


def parse_timeline(timestamps, plot):
    for timestamp in timestamps:
        if isinstance(timestamp, str):
            timestamp_dict = json.loads(timestamp)
        else:
            timestamp_dict = timestamp
        time_val = timestamp_dict["time"]
        actions = [
            timestamp_dict["suspect_1_action"],
            timestamp_dict["suspect_2_action"],
            timestamp_dict["suspect_3_action"],
            timestamp_dict["suspect_4_action"],
        ]
        plot.add_timestamp_to_timeline(Timestamp(time_val, actions))


def write_timeline(plot, response_format=None):
    """
    Generate all 10 timeline timestamps in a SINGLE API call (was 10 calls).
    Falls back per-timestamp if the batch parse fails.
    """
    summary = plot.get_summary()

    # Build interaction hints
    interaction_notes = []
    for i, interaction in enumerate(plot.shared_interactions):
        if interaction.interaction_id is not None:
            interaction_notes.append(
                f"  - Timestamp {i+1}: {interaction.suspect_a} and {interaction.suspect_b} "
                f"must interact and mention each other by name."
            )
    interaction_block = "\n".join(interaction_notes) if interaction_notes else "  (none)"

    prompt = f"""You are writing a complete 10-timestamp murder mystery timeline in 15-minute intervals.

CASE BACKGROUND:
{summary}

MANDATORY INTERACTIONS:
{interaction_block}

Generate EXACTLY 10 timestamps. Return a JSON array of 10 objects, each with ONLY these keys:
  "time"            — format "HH:MM AM/PM"
  "suspect_1_action" — 1-2 sentences what suspect 1 is doing
  "suspect_2_action" — 1-2 sentences what suspect 2 is doing
  "suspect_3_action" — 1-2 sentences what suspect 3 is doing
  "suspect_4_action" — 1-2 sentences what suspect 4 is doing

Rules:
- ALL 4 suspects must have an action at EVERY timestamp.
- Where an interaction is required, the suspect's action MUST name the other suspect.
- Show how the murderer covertly plots and executes the crime.
- Return ONLY the raw JSON array — no markdown fences, no commentary."""

    print("⏳ Generating full timeline (1 API call)...")
    result = query_text(
        system_prompt="You are a murder mystery story generator. Return only valid JSON.",
        messages_or_prompt=prompt,
        max_tokens=3500,
        temperature=0.75
    )

    log_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "timestamps.txt"
    )
    timestamps = []

    if result:
        try:
            match = re.search(r'\[[\s\S]*\]', result)
            if match:
                parsed = json.loads(match.group(0))
                with open(log_path, "a") as f:
                    for i, ts in enumerate(parsed[:10]):
                        f.write(f"Timestamp {i+1}:\n{json.dumps(ts)}\n\n")
                timestamps = [json.dumps(ts) for ts in parsed[:10]]
                print(f"✅ Timeline generated: {len(timestamps)} timestamps in 1 API call")
            else:
                print("⚠️ No JSON array found in timeline response")
        except (json.JSONDecodeError, AttributeError) as e:
            print(f"⚠️ Failed to parse timeline JSON: {e}")

    # Fill any missing timestamps with fallbacks
    while len(timestamps) < 10:
        i = len(timestamps) + 1
        print(f"⚠️ Using fallback for timestamp {i}")
        timestamps.append(get_fallback_timestamp(i))

    parse_timeline(timestamps[:10], plot)