"""
Entry point for the Holmes AI Murder Mystery Game
Now supports multi-LLM + safe fallback (NO OpenAI dependency)
"""

import os
import time
import traceback
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

from modules.make_save import make_save
from modules.story_init import initialize_story
from story_elements.pickle_plot import save_plot, load_plot
from modules.load_save import get_latest_saves
from suspect_agents.run_game import build_and_run_agents


def is_valid_save(save_path):
    """
    Checks if required save files exist
    """
    required_files = ["plot.pkl"]

    for file in required_files:
        if not os.path.exists(os.path.join(save_path, file)):
            return False
    return True


def new_game():
    """
    Generates a new game safely with retries.
    """
    retries = 0
    max_retries = 3

    while retries < max_retries:
        save_path = None

        try:
            save_path = make_save()
            print(f"📁 Save folder created: {save_path}")

            plot = initialize_story(save_path)

            if plot is None:
                raise ValueError("Story generation returned None")

            # 🔥 SAVE PLOT
            save_plot(plot, save_path)

            # 🔍 VERIFY SAVE
            if not is_valid_save(save_path):
                raise Exception("Save failed: plot.pkl not found")

            print(f"✅ Game saved successfully at: {save_path}")
            print(f"📄 Files: {os.listdir(save_path)}")

            return plot

        except Exception as e:
            retries += 1
            print(f"\n❌ Error in story generation: {e}")
            traceback.print_exc()

            if retries < max_retries:
                print("🔁 Retrying...\n")
                time.sleep(2)

                # 🧹 Clean broken save folder
                if save_path and os.path.exists(save_path):
                    try:
                        for f in os.listdir(save_path):
                            os.remove(os.path.join(save_path, f))
                        os.rmdir(save_path)
                    except Exception as cleanup_error:
                        print(f"⚠️ Cleanup failed: {cleanup_error}")
            else:
                print("🚫 Max retries reached. Could not generate game.")
                return None


def load_game():
    """
    Loads latest saved game safely
    """
    try:
        save_path = get_latest_saves()

        print(f"📂 Selected save: {save_path}")

        # 🔥 VALIDATION BEFORE LOAD
        if not is_valid_save(save_path):
            print("⚠️ This save is corrupted (missing plot.pkl). Try another.")
            return None

        plot = load_plot(save_path)

        if plot is None:
            raise ValueError("Loaded plot is None")

        print("✅ Save loaded successfully")
        return plot

    except Exception as e:
        print(f"❌ Error loading game: {e}")
        traceback.print_exc()
        return None


def main():
    """
    Main game loop
    """

    while True:
        try:
            load_or_save = int(input("""
Welcome!

1. Generate a new game
2. Load a save

Enter choice: """))

            if load_or_save in [1, 2]:
                break
            else:
                print("⚠️ Please choose 1 or 2")

        except ValueError:
            print("⚠️ Enter a valid number")

    # Generate or load
    if load_or_save == 1:
        print("\n🎮 Generating new game...\n")
        plot = new_game()
    else:
        print("\n📂 Loading saved game...\n")
        plot = load_game()

    # 🚨 CRITICAL FIX: Prevent crash
    if plot is None:
        print("❌ Game could not start due to errors.")
        return

    # Run game
    build_and_run_agents(plot=plot)


if __name__ == "__main__":
    main()