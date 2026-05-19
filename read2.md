# Holmes UI — Setup Guide

## File Placement

Copy files into your existing Holmes project like this:

```
C:\Projects\holmes\
├── app.py                        ← NEW (copy here)
├── generate_sounds.py            ← NEW (run once)
├── main.py                       ← existing
├── modules/
├── suspect_agents/
├── story_elements/
├── LLM_functions/
├── prompt_templates/
├── saves/
├── templates/
│   └── index.html                ← NEW (copy here)
└── static/
    ├── css/
    │   └── style.css             ← NEW
    ├── js/
    │   └── game.js               ← NEW
    └── sounds/                   ← NEW folder
        ├── click.wav
        ├── type.wav
        ├── reveal.wav
        ├── win.wav
        ├── lose.wav
        └── ambient.wav
```

## Step 1 — Install Flask

```bash
pip install flask
```

## Step 2 — Generate sounds

```bash
python generate_sounds.py
```

Then update the `<audio>` tags in `templates/index.html` — change `.mp3` to `.wav`:
```html
<audio id="sfx-click" src="/static/sounds/click.wav" ...>
```
(Or drop real .mp3 files into static/sounds/ instead)

## Step 3 — Run

```bash
python app.py
```

Then open your browser to: **http://localhost:5000**

## Notes

- The UI runs alongside your existing `main.py` — both work independently
- `suspect_agent.py` still needs the OpenAI→Groq migration for the interrogation
  to work. Until then, the UI will work for everything except live suspect responses.
- Ambient music plays automatically when a game starts
- TTS narration uses the browser's built-in Web Speech API (no API key needed)
- The case file overlay shows the full story summary and suspect list
- Use the notes sidebar to track your observations during interrogation