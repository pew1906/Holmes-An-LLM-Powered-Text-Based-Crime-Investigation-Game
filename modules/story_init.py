import os
import re
import json
import threading

from LLM_functions.set_up_story import set_up_story_func
from LLM_functions.shared_events import shared_events_func
from LLM_functions.write_timestamp import write_timestamp_func
from .shared_convo_gen import generate_shared_interactions
from .parse_shared_events import parse_shared_interactions
from .suspect_init import write_suspect_account
from .write_timeline import write_timeline
from .parse_story import parse_story
from prompt_templates.story_init import author_template
from prompt_templates.shared_events import shared_events_template

from model_config import query_structured as query_groq_structured, query_text



# ---------------- FALLBACK ---------------- #

def fallback_story():
    print("⚠️ Using fallback story")
    return {
        "plot_details": {
            "summary": "The annual Sapphire Gala at the prestigious Maharaja Grand Hotel in Mumbai was supposed to be a night of glamour and celebration. The city's elite had gathered under crystal chandeliers and silk canopies to honor philanthropist Mr. Vikram Sharma's lifetime achievement award. But at the stroke of midnight, as the champagne flowed and the orchestra played its final waltz, Mr. Sharma was found slumped over the grand piano in the east ballroom — his champagne glass shattered on the marble floor, a look of frozen surprise etched onto his face. The hotel was immediately locked down, and four guests found themselves unable to explain their whereabouts during those fateful fifteen minutes.",
            "victim": {"name": "Vikram Sharma", "bio": "Vikram Sharma was a self-made billionaire and ruthless real estate mogul who built his empire on broken promises and leveraged buyouts. Publicly celebrated as a philanthropist, privately he was feared for his ability to destroy careers with a single phone call. His death sent shockwaves through Mumbai's elite circles, though few shed genuine tears."},
            "murder_details": {
                "murder_description": "Mr. Sharma was poisoned with a lethal dose of potassium cyanide dissolved in his vintage Dom Pérignon champagne. The poison acted within minutes, causing cardiac arrest as he attempted to play a celebratory tune on the grand piano. The glass was discovered shattered beside him, its contents already seeping into the cracks of the antique marble floor.",
                "murder_setting": "The east ballroom of the Maharaja Grand Hotel, adjacent to the private terrace.",
                "murder_weapon": "Poisoned champagne glass laced with potassium cyanide.",
                "murder_action": "Rohan Verma slipped potassium cyanide into Mr. Sharma's personal champagne glass during the toast, resulting in Vikram Sharma's death."
            }
        },
        "suspect_1": {"name": "Asha Mehta", "bio": "Asha Mehta served as Mr. Sharma's loyal executive assistant for twelve years, managing his empire's darkest secrets with unflinching efficiency. Beneath her composed exterior lay a woman who had sacrificed her personal life for a man who never once acknowledged her dedication. She had recently discovered Sharma planned to fire her and replace her with a younger candidate, erasing her years of service without so much as a severance package.", "tag_1": "Loyal", "tag_2": "Secretive", "tag_3": "Ambitious", "tag_4": "Dedicated", "tag_5": "Nervous", "victim_connection": "Long-time executive assistant who managed all of Sharma's business affairs and personal correspondence. She knew more about his hidden dealings than anyone alive.", "guilty": False},
        "suspect_2": {"name": "Rohan Verma", "bio": "Rohan Verma was Sharma's former business partner whose charming smile concealed a calculating mind capable of extraordinary patience and cruelty. Once the co-founder of Sharma Enterprises, Rohan was systematically pushed out of the company through a series of fraudulent stock dilutions that left him nearly bankrupt. He spent three years rebuilding his reputation while secretly plotting the perfect revenge against the man who stole everything from him.", "tag_1": "Charismatic", "tag_2": "Calculated", "tag_3": "Greedy", "tag_4": "Confident", "tag_5": "Deceptive", "victim_connection": "Former business partner who was betrayed and forced out of Sharma Enterprises through fraudulent stock manipulation.", "guilty": True},
        "suspect_3": {"name": "Kabir Singh", "bio": "Kabir Singh had been the Sharma family's trusted personal driver for over fifteen years, a quiet man who observed everything from behind the wheel. He lived modestly despite years of faithful service, supporting his ailing mother on a salary that Sharma had not raised in seven years. What few people knew was that Kabir had recently overheard Sharma discussing plans to evict his mother from her rent-controlled apartment — one of many properties Sharma was developing.", "tag_1": "Humble", "tag_2": "Loyal", "tag_3": "Quiet", "tag_4": "Observant", "tag_5": "Hardworking", "victim_connection": "Trusted personal driver for fifteen years who was privy to many private conversations and knew Sharma's daily routines intimately.", "guilty": False},
        "suspect_4": {"name": "Neha Joshi", "bio": "Neha Joshi was Sharma's elegant neighbor and a celebrated interior designer whose charm masked a desperate financial situation. She had invested her entire savings in a luxury property development deal with Sharma that had gone catastrophically wrong, leaving her on the brink of bankruptcy. Behind her warm smiles at society gatherings, she harbored a cold fury toward the man who had assured her the investment was 'absolutely risk-free' while knowing full well it would fail.", "tag_1": "Kind", "tag_2": "Curious", "tag_3": "Gentle", "tag_4": "Concerned", "tag_5": "Inquisitive", "victim_connection": "Neighbor and former business associate who lost her life savings in a failed property deal Sharma had guaranteed.", "guilty": False},
        "theme_colors": {
            "gold": "#c8922a",
            "paper": "#f2e8d0",
            "ink": "#1a1208",
            "blood": "#8b1a1a"
        }
    }


def fallback_shared_events(plot):
    print("⚠️ Using fallback shared events")
    suspects = plot.suspects
    names = [s.name for s in suspects]
    return {
        f"timestamp_{i+1}": {
            "time": f"{8+i//4:02d}:{(i%4)*15:02d} AM",
            "shared_event": f"Guests mingle at the event.",
            "suspect_interaction_pairs": {
                "suspect_a": names[i % 4],
                "suspect_b": names[(i+1) % 4],
                "interaction_id": f"interaction_{i+1}"
            }
        }
        for i in range(10)
    }


# ---------------- SAVE FUNCTIONS ---------------- #

def save_schema(plot, save_path: str):
    with open(f"{save_path}/plot_overview.txt", "w") as f:
        f.write(plot.get_summary())


def save_shared_events(shared_events, save_path: str):
    with open(f"{save_path}/shared_events.txt", "w") as f:
        json.dump(shared_events, f, indent=4)


def save_shared_interactions(plot, save_path: str):
    with open(f"{save_path}/shared_interactions.txt", "w") as f:
        for interaction in plot.shared_interactions:
            if interaction.interaction_content:
                f.write(f"TIME: {interaction.time}\n\n")
                f.write(f"Suspect a: {interaction.suspect_a}\n")
                f.write(f"Suspect b: {interaction.suspect_b}\n\n")
                f.write(f"{interaction.interaction_content}\n\n")


# ---------------- CORE FUNCTION ---------------- #

def initialize_story(save_path: str, theme: str = "Classic Murder Mystery", log_callback=None):
    def log_out(msg):
        print(msg)
        if log_callback:
            log_callback(msg)

    log_out(f"🧠 Generating story with theme {theme}...")

    # ---------------- STEP 1: STORY ---------------- #

    user_prompt = f"""Generate a compelling murder mystery story. The theme of the story MUST be: {theme}.

REQUIREMENTS:
- There must be exactly 1 victim and exactly 4 suspects (3 innocent, 1 guilty).
- The `summary` MUST be 3-5 rich, atmospheric sentences describing the setting, event, and circumstances of the murder. Make it vivid and immersive.
- Each suspect's `bio` MUST be 2-4 detailed sentences with personality, background, and motives.
- Each suspect's `victim_connection` MUST be 1-2 sentences explaining their specific relationship to the victim.
- The `murder_description` MUST be 2-3 sentences describing how the murder occurred.
- All characters, settings, murder methods, and atmosphere MUST strongly reflect the theme: {theme}.
- Include compelling red herrings so that every suspect appears to have a plausible motive.
- Fill in ALL fields completely. Do not leave any field empty or with placeholder text."""

    story_data = query_groq_structured(
        system_prompt=author_template,
        user_prompt=user_prompt,
        func_schema=set_up_story_func
    )

    if not story_data:
        story_data = fallback_story()

    try:
        plot, suspects = parse_story(story_data)
        if "theme_colors" in story_data:
            plot.theme_colors = story_data["theme_colors"]
    except Exception as e:
        log_out(f"❌ parse_story failed: {e}")
        import traceback; traceback.print_exc()
        story_data = fallback_story()
        plot, suspects = parse_story(story_data)
        if hasattr(plot, "theme_colors") is False:
            plot.theme_colors = None

    if plot is None:
        log_out("❌ Plot is None → abort")
        return None

    save_schema(plot, save_path)

    # ---------------- STEP 2: SHARED EVENTS ---------------- #

    log_out("🔗 Generating shared events...")

    shared_data = query_groq_structured(
        system_prompt=shared_events_template.format(story_schema=json.dumps(story_data)),
        user_prompt="Generate the shared events and suspect interactions for this story.",
        func_schema=shared_events_func
    )

    if not shared_data:
        shared_data = fallback_shared_events(plot)

    parse_shared_interactions(shared_data, plot)
    save_shared_events(shared_data, save_path)

    # ---------------- STEP 3: TIMELINE ---------------- #
    log_out("⏳ Writing timeline...")
    write_timeline(plot, write_timestamp_func)

    # ---------------- STEP 4: CONVERSATIONS ---------------- #
    log_out("💬 Generating interactions...")
    generate_shared_interactions(plot)
    save_shared_interactions(plot, save_path)

    # ---------------- STEP 5: SUSPECT ACCOUNTS ---------------- #

    accounts_path = os.path.join(save_path, "accounts")
    os.makedirs(accounts_path, exist_ok=True)

    threads = []
    for i in range(4):
        log_out(f"🧍 Creating suspect {i+1}...")
        t = threading.Thread(
            target=write_suspect_account,
            args=(plot, i, accounts_path)
        )
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    log_out("✅ Story generation complete!")
    return plot