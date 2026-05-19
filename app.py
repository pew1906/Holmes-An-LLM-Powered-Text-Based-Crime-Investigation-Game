"""
Holmes - Flask Web UI
Drop this app.py into your project root (next to main.py).
Run with: python app.py
"""

import os
import sys
import json
import threading
import traceback
from flask import Flask, render_template, request, jsonify, session
from dotenv import load_dotenv

load_dotenv(override=True)

# Add project root to path so existing modules work
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.make_save import make_save
from modules.story_init import initialize_story
from modules.load_save import get_latest_saves
from story_elements.pickle_plot import save_plot, load_plot
from suspect_agents.suspect_agent import SuspectAgent

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Global game state (single-user local app)
game_state = {
    "plot": None,
    "agents": [],
    "current_agent_index": None,
    "generating": False,
    "generation_log": [],
    "saves": []
}


import builtins

_original_print = builtins.print

def _intercepted_print(*args, **kwargs):
    _original_print(*args, **kwargs)
    if kwargs.get("file", sys.stdout) == sys.stdout:
        msg = " ".join(str(a) for a in args)
        if game_state.get("generating"):
            game_state["generation_log"].append(msg)

builtins.print = _intercepted_print

def log(msg):
    print(msg)


def is_valid_save(save_path):
    return os.path.exists(os.path.join(save_path, "plot.pkl"))


def build_agents(plot):
    agents = []
    for i in range(4):
        agent = SuspectAgent(plot, i)
        agents.append(agent)
    return agents


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/saves")
def list_saves():
    base = "saves"
    if not os.path.exists(base):
        return jsonify([])
    all_saves = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
    sorted_saves = sorted(all_saves, reverse=True)[:10]
    valid = [s for s in sorted_saves if is_valid_save(os.path.join(base, s))]
    return jsonify(valid)


@app.route("/api/new_game", methods=["POST"])
def new_game():
    if game_state["generating"]:
        return jsonify({"error": "Already generating"}), 400

    data = request.get_json(silent=True) or {}
    theme = data.get("theme", "Classic Murder Mystery")

    game_state["generating"] = True
    game_state["generation_log"] = []

    def run():
        retries = 0
        max_retries = 3
        while retries < max_retries:
            save_path = None
            try:
                save_path = make_save()
                log(f"📁 Save folder created: {save_path}")
                plot = initialize_story(save_path, theme=theme, log_callback=log)
                if plot is None:
                    raise ValueError("Story generation returned None")
                save_plot(plot, save_path)
                if not is_valid_save(save_path):
                    raise Exception("Save failed: plot.pkl not found")
                log("✅ Story generated successfully!")
                game_state["plot"] = plot
                game_state["agents"] = build_agents(plot)
                game_state["current_agent_index"] = None
                game_state["generating"] = False
                return
            except Exception as e:
                retries += 1
                log(f"❌ Error: {e}")
                if retries < max_retries:
                    log("🔁 Retrying...")
                else:
                    log("🚫 Max retries reached.")
                    game_state["generating"] = False

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"status": "started"})


@app.route("/api/load_game", methods=["POST"])
def load_game():
    data = request.json
    save_name = data.get("save_name")
    save_path = os.path.join("saves", save_name)

    if not is_valid_save(save_path):
        return jsonify({"error": "Corrupted save"}), 400

    try:
        plot = load_plot(save_path)
        if plot is None:
            return jsonify({"error": "Failed to load plot"}), 500
        game_state["plot"] = plot
        game_state["agents"] = build_agents(plot)
        game_state["current_agent_index"] = None
        return jsonify({"status": "loaded", "summary": plot.get_summary()})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/generation_status")
def generation_status():
    plot = game_state["plot"]
    summary = None
    suspects = []
    theme_colors = None

    if plot:
        summary = plot.get_summary()
        theme_colors = getattr(plot, "theme_colors", None)
        for i, s in enumerate(plot.suspects):
            suspects.append({
                "index": i,
                "name": s.name,
                "bio": s.bio,
                "tags": s.tags if hasattr(s, "tags") else [],
            })

    return jsonify({
        "generating": game_state["generating"],
        "log": game_state["generation_log"],
        "ready": plot is not None,
        "summary": summary,
        "suspects": suspects,
        "theme_colors": theme_colors
    })


@app.route("/api/select_suspect", methods=["POST"])
def select_suspect():
    data = request.json
    idx = data.get("index")
    if idx is None or idx < 0 or idx >= len(game_state["agents"]):
        return jsonify({"error": "Invalid suspect"}), 400
    game_state["current_agent_index"] = idx
    suspect = game_state["plot"].suspects[idx]
    return jsonify({
        "name": suspect.name,
        "bio": suspect.bio,
        "tags": suspect.tags if hasattr(suspect, "tags") else []
    })


@app.route("/api/interrogate", methods=["POST"])
def interrogate():
    data = request.json
    question = data.get("question", "").strip()
    idx = game_state["current_agent_index"]

    if idx is None:
        return jsonify({"error": "No suspect selected"}), 400
    if not question:
        return jsonify({"error": "Empty question"}), 400

    try:
        agent = game_state["agents"][idx]
        response = agent.get_suspect_response(question)
        return jsonify({"response": response})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/indict", methods=["POST"])
def indict():
    data = request.json
    idx = data.get("index")
    if idx is None or idx < 0 or idx >= len(game_state["agents"]):
        return jsonify({"error": "Invalid suspect"}), 400

    suspect = game_state["plot"].suspects[idx]
    guilty = suspect.guilty
    return jsonify({
        "correct": guilty,
        "name": suspect.name,
        "message": "You solved the case! Justice is served." if guilty else f"{suspect.name} is innocent. The real killer walks free..."
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)