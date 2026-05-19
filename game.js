/* ═══════════════════════════════════════════
   HOLMES — Game UI Logic
   Typewriter effect, TTS narration, ambient audio,
   suspect interrogation, case file, notes
═══════════════════════════════════════════ */

const UI = (() => {

    // ── State ──────────────────────────────────────────
    const state = {
        currentSuspectIndex: null,
        notes: [],
        casefileOpen: false,
        indictOpen: false,
        suspects: [],
        summary: "",
        speechEnabled: true,
        musicStarted: false,
        pollInterval: null,
        suspectVoices: {},
        theme: "Classic Murder Mystery"
    };

    // ── Audio ──────────────────────────────────────────
    const Audio = {
        play(id) {
            try {
                const el = document.getElementById(id);
                if (el) { el.currentTime = 0; el.play().catch(() => { }); }
            } catch (e) { }
        },
        startMusic() {
            if (state.musicStarted) return;
            const music = document.getElementById("music-ambient");
            if (music) {
                music.volume = 0.18;
                music.play().then(() => {
                    state.musicStarted = true;
                }).catch(() => { });
            }
        },
        stopMusic() {
            const music = document.getElementById("music-ambient");
            if (music) music.pause();
        }
    };

    // ── Speech (TTS) ───────────────────────────────────
    const Speech = {
        synth: window.speechSynthesis,
        currentUtterance: null,

        speak(text, options = {}) {
            if (!state.speechEnabled || !this.synth) return;
            this.stop();
            // Strip to reasonable length for narration
            const clean = text.replace(/[*_#]/g, "").substring(0, 400);
            const utter = new SpeechSynthesisUtterance(clean);
            utter.rate = options.rate || 0.88;
            utter.pitch = options.pitch || 0.9;
            utter.volume = options.volume || 0.85;

            const voices = this.synth.getVoices();
            
            // Assign a specific voice if suspectIndex is provided
            if (options.suspectIndex !== undefined && voices.length > 0) {
                if (!state.suspectVoices[options.suspectIndex]) {
                    // Filter for a variety of distinctive voices (offsetting by index to ensure difference)
                    const englishVoices = voices.filter(v => v.lang.startsWith("en"));
                    const voiceOptions = englishVoices.length > 0 ? englishVoices : voices;
                    // Hash index or just offset to pick a unique voice
                    const pickIndex = (options.suspectIndex * 3 + 2) % voiceOptions.length;
                    state.suspectVoices[options.suspectIndex] = voiceOptions[pickIndex];
                }
                utter.voice = state.suspectVoices[options.suspectIndex];
            } else {
                // Narrator voice fallback
                const preferred = voices.find(v =>
                    v.name.includes("Google UK English Male") ||
                    v.name.includes("Daniel") ||
                    v.name.includes("Arthur") ||
                    v.lang === "en-GB"
                );
                if (preferred) utter.voice = preferred;
            }

            this.currentUtterance = utter;
            this.synth.speak(utter);
        },

        stop() {
            if (this.synth) this.synth.cancel();
        }
    };

    // ── Particles ──────────────────────────────────────
    function spawnParticles() {
        const container = document.getElementById("particles");
        if (!container) return;
        for (let i = 0; i < 25; i++) {
            const p = document.createElement("div");
            p.className = "particle";
            const x = Math.random() * 100;
            const drift = (Math.random() - 0.5) * 80;
            const duration = 8 + Math.random() * 12;
            const delay = Math.random() * 10;
            p.style.cssText = `
        left: ${x}%; bottom: -10px;
        --drift: ${drift}px;
        animation-duration: ${duration}s;
        animation-delay: ${delay}s;
        opacity: 0;
      `;
            container.appendChild(p);
        }
    }

    // ── Typewriter ─────────────────────────────────────
    function typewriter(element, text, speed = 22, onDone) {
        element.textContent = "";
        const cursor = document.createElement("span");
        cursor.className = "typewriter-cursor";
        element.appendChild(cursor);

        let i = 0;
        const interval = setInterval(() => {
            if (i < text.length) {
                element.insertBefore(document.createTextNode(text[i]), cursor);
                // Subtle type sound every ~5 chars
                if (i % 5 === 0) Audio.play("sfx-type");
                i++;
            } else {
                clearInterval(interval);
                cursor.remove();
                if (onDone) onDone();
            }
        }, speed);
        return interval;
    }

    // ── Screen transitions ─────────────────────────────
    function showScreen(id) {
        document.querySelectorAll(".screen").forEach(s => {
            s.classList.remove("active");
        });
        const target = document.getElementById(id);
        if (target) {
            target.classList.add("active");
        }
    }

    // ── Avatar emoji by bio keywords ──────────────────
    function getAvatar(suspect) {
        const bio = (suspect.bio || "").toLowerCase();
        const name = (suspect.name || "").toLowerCase();
        if (bio.includes("driver") || bio.includes("chauffeur")) return "🚗";
        if (bio.includes("assistant") || bio.includes("secretary")) return "📋";
        if (bio.includes("neighbor") || bio.includes("family")) return "🏠";
        if (bio.includes("partner") || bio.includes("business")) return "💼";
        if (bio.includes("doctor") || bio.includes("medical")) return "🩺";
        if (bio.includes("chef") || bio.includes("cook")) return "👨‍🍳";
        if (bio.includes("lawyer") || bio.includes("attorney")) return "⚖️";
        return ["🕵️", "👤", "🎭", "🃏"][Math.floor(Math.random() * 4)];
    }

    // ── Build suspect roster ───────────────────────────
    function buildRoster(suspects) {
        const roster = document.getElementById("suspect-roster");
        roster.innerHTML = "";
        suspects.forEach((s, i) => {
            const card = document.createElement("div");
            card.className = "suspect-card";
            card.id = `suspect-card-${i}`;
            card.innerHTML = `
        <div class="suspect-card-name">${getAvatar(s)} ${s.name}</div>
        <div class="suspect-card-bio">${s.bio}</div>
      `;
            card.onclick = () => selectSuspect(i);
            roster.appendChild(card);
        });
    }

    // ── Select suspect ─────────────────────────────────
    async function selectSuspect(index) {
        Audio.play("sfx-click");

        // Update card highlight
        document.querySelectorAll(".suspect-card").forEach((c, i) => {
            c.classList.toggle("active", i === index);
        });

        const res = await fetch("/api/select_suspect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ index })
        });
        const data = await res.json();
        if (data.error) { console.error(data.error); return; }

        state.currentSuspectIndex = index;

        // Update portrait
        const suspect = state.suspects[index];
        document.getElementById("portrait-avatar").textContent = getAvatar(suspect);
        document.getElementById("active-suspect-name").textContent = data.name;

        const tagsEl = document.getElementById("active-suspect-tags");
        tagsEl.innerHTML = (data.tags || []).map(t => `<span class="tag">${t}</span>`).join("");

        const display = document.getElementById("suspect-display");
        display.classList.remove("hidden");

        // Clear dialogue
        const content = document.getElementById("dialogue-content");
        content.innerHTML = "";

        // Greeting narration
        const greeting = `You are now speaking with ${data.name}.`;
        Audio.play("sfx-reveal");
        Speech.speak(greeting, { pitch: 1.1, rate: 0.9 });

        // Enable input
        document.getElementById("question-input").disabled = false;
        document.querySelector(".btn-ask").disabled = false;
        document.getElementById("question-input").focus();
    }

    // ── Ask question ───────────────────────────────────
    async function askQuestion() {
        if (state.currentSuspectIndex === null) return;

        const input = document.getElementById("question-input");
        const question = input.value.trim();
        if (!question) return;

        input.value = "";
        input.disabled = true;
        document.querySelector(".btn-ask").disabled = true;

        Audio.play("sfx-click");

        const content = document.getElementById("dialogue-content");

        // Detective line
        const detEntry = document.createElement("div");
        detEntry.className = "dialogue-entry";
        detEntry.innerHTML = `
      <div class="dialogue-label">DETECTIVE</div>
      <div class="dialogue-detective">${question}</div>
    `;
        content.appendChild(detEntry);

        // Thinking indicator
        const thinkingEl = document.createElement("div");
        thinkingEl.className = "thinking-dots";
        thinkingEl.innerHTML = `<span></span><span></span><span></span>`;
        content.appendChild(thinkingEl);
        scrollDialogue();

        // Fetch response
        let responseText = "";
        try {
            const res = await fetch("/api/interrogate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question })
            });
            const data = await res.json();
            responseText = data.error ? `[Error: ${data.error}]` : data.response;
        } catch (e) {
            responseText = "[Connection error]";
        }

        thinkingEl.remove();

        // Suspect response with typewriter
        const suspectName = state.suspects[state.currentSuspectIndex]?.name || "Suspect";
        const suspEntry = document.createElement("div");
        suspEntry.className = "dialogue-entry";
        const textSpan = document.createElement("div");
        textSpan.className = "dialogue-suspect";
        suspEntry.innerHTML = `<div class="dialogue-label">${suspectName.toUpperCase()}</div>`;
        suspEntry.appendChild(textSpan);
        content.appendChild(suspEntry);
        scrollDialogue();

        Audio.play("sfx-reveal");

        typewriter(textSpan, responseText, 20, () => {
            // Narrate after typing with distinct suspect voice
            Speech.speak(responseText, { rate: 0.85, pitch: 0.88, suspectIndex: state.currentSuspectIndex });
            input.disabled = false;
            document.querySelector(".btn-ask").disabled = false;
            input.focus();
            scrollDialogue();
        });
    }

    function scrollDialogue() {
        const area = document.getElementById("dialogue-area");
        setTimeout(() => { area.scrollTop = area.scrollHeight; }, 50);
    }

    // ── Case File ──────────────────────────────────────
    function toggleCaseFile() {
        const overlay = document.getElementById("overlay-casefile");
        state.casefileOpen = !state.casefileOpen;

        if (state.casefileOpen) {
            // Build content
            const content = document.getElementById("casefile-content");
            content.innerHTML = "";

            const summaryEl = document.createElement("div");
            summaryEl.innerHTML = `<h3>CASE SUMMARY</h3><p>${state.summary || "No summary available."}</p>`;
            content.appendChild(summaryEl);

            if (state.suspects.length) {
                const suspectsEl = document.createElement("div");
                suspectsEl.innerHTML = `<h3>SUSPECTS</h3>`;
                state.suspects.forEach((s, i) => {
                    const p = document.createElement("p");
                    p.innerHTML = `<strong>${getAvatar(s)} ${s.name}</strong> — ${s.bio}`;
                    suspectsEl.appendChild(p);
                });
                content.appendChild(suspectsEl);
            }

            overlay.classList.remove("hidden");
            Audio.play("sfx-click");
        } else {
            overlay.classList.add("hidden");
        }
    }

    // ── Indict ─────────────────────────────────────────
    function showIndict() {
        const overlay = document.getElementById("overlay-indict");
        const list = document.getElementById("indict-list");
        list.innerHTML = "";

        state.suspects.forEach((s, i) => {
            const opt = document.createElement("div");
            opt.className = "indict-option";
            opt.innerHTML = `
        <div class="indict-avatar">${getAvatar(s)}</div>
        <div>
          <div class="indict-name">${s.name}</div>
          <div class="indict-bio">${s.bio}</div>
        </div>
      `;
            opt.onclick = () => indictSuspect(i);
            list.appendChild(opt);
        });

        overlay.classList.remove("hidden");
        Audio.play("sfx-click");
    }

    function hideIndict() {
        document.getElementById("overlay-indict").classList.add("hidden");
    }

    async function indictSuspect(index) {
        hideIndict();
        Audio.play("sfx-click");

        const res = await fetch("/api/indict", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ index })
        });
        const data = await res.json();

        showVerdict(data.correct, data.name, data.message);
    }

    function showVerdict(correct, name, message) {
        const overlay = document.getElementById("overlay-verdict");
        const icon = document.getElementById("verdict-icon");
        const title = document.getElementById("verdict-title");
        const msg = document.getElementById("verdict-message");

        if (correct) {
            icon.textContent = "🏆";
            title.textContent = "CASE SOLVED";
            title.className = "verdict-title win";
            Audio.play("sfx-win");
            Speech.speak("Brilliant, Detective. Justice is served.", { pitch: 1.0, rate: 0.85 });
        } else {
            icon.textContent = "💀";
            title.textContent = "WRONG SUSPECT";
            title.className = "verdict-title lose";
            Audio.play("sfx-lose");
            Speech.speak("The killer walks free. You have failed.", { pitch: 0.75, rate: 0.8 });
        }

        msg.textContent = message;
        overlay.classList.remove("hidden");
    }

    // ── Notes ──────────────────────────────────────────
    function addNote() {
        const text = prompt("Add a case note:");
        if (!text || !text.trim()) return;
        state.notes.push(text.trim());

        const notesEl = document.getElementById("case-notes");
        const placeholder = notesEl.querySelector(".note-placeholder");
        if (placeholder) placeholder.remove();

        const note = document.createElement("div");
        note.className = "note-item";
        note.textContent = text.trim();
        notesEl.appendChild(note);
        Audio.play("sfx-click");
    }

    // ── New game flow ──────────────────────────────────
    async function showNewGame() {
        Audio.play("sfx-click");
        Audio.startMusic();
        
        const themeInputEl = document.getElementById("theme-input");
        state.theme = themeInputEl && themeInputEl.value.trim() ? themeInputEl.value.trim() : "Classic Murder Mystery";
        
        showScreen("screen-generating");

        await fetch("/api/new_game", { 
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ theme: state.theme })
        });

        const logEl = document.getElementById("generation-log");

        state.pollInterval = setInterval(async () => {
            const res = await fetch("/api/generation_status");
            const data = await res.json();

            // Update log
            logEl.innerHTML = data.log.slice(-12).map(l => `<div>${l}</div>`).join("");
            logEl.scrollTop = logEl.scrollHeight;

            if (data.ready && !data.generating) {
                clearInterval(state.pollInterval);
                state.suspects = data.suspects;
                state.summary = data.summary;
                
                // Apply theme colors dynamically
                if (data.theme_colors) {
                    const root = document.documentElement;
                    if (data.theme_colors.gold) root.style.setProperty('--gold', data.theme_colors.gold);
                    if (data.theme_colors.paper) root.style.setProperty('--paper', data.theme_colors.paper);
                    if (data.theme_colors.ink) root.style.setProperty('--ink', data.theme_colors.ink);
                    if (data.theme_colors.blood) root.style.setProperty('--blood', data.theme_colors.blood);
                }
                
                // Set Pollinations AI background image based on the generated theme
                const bgUrl = `https://image.pollinations.ai/prompt/${encodeURIComponent(state.theme + " murder mystery atmospheric dark wallpaper")}?width=1920&height=1080&nologo=true`;
                document.body.style.backgroundImage = `url('${bgUrl}')`;
                document.body.style.backgroundSize = "cover";
                document.body.style.backgroundPosition = "center";
                document.body.style.backgroundAttachment = "fixed";

                launchGame();
            }

            if (!data.generating && !data.ready) {
                clearInterval(state.pollInterval);
                logEl.innerHTML += "<div>❌ Generation failed. Please try again.</div>";
            }
        }, 1500);
    }

    // ── Load game flow ─────────────────────────────────
    async function showLoadGame() {
        Audio.play("sfx-click");
        showScreen("screen-load");

        const res = await fetch("/api/saves");
        const saves = await res.json();
        const listEl = document.getElementById("saves-list");
        listEl.innerHTML = "";

        if (!saves.length) {
            listEl.innerHTML = `<div class="loading-text">No save files found.</div>`;
            return;
        }

        saves.forEach(save => {
            const item = document.createElement("div");
            item.className = "save-item";
            item.textContent = save;
            item.onclick = () => loadGame(save);
            listEl.appendChild(item);
        });
    }

    async function loadGame(saveName) {
        Audio.play("sfx-click");
        Audio.startMusic();
        showScreen("screen-generating");

        const logEl = document.getElementById("generation-log");
        logEl.innerHTML = "<div>📂 Loading save file...</div>";

        const res = await fetch("/api/load_game", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ save_name: saveName })
        });
        const data = await res.json();

        if (data.error) {
            logEl.innerHTML += `<div>❌ ${data.error}</div>`;
            return;
        }

        // Fetch suspects
        const statusRes = await fetch("/api/generation_status");
        const status = await statusRes.json();
        state.suspects = status.suspects;
        state.summary = status.summary;

        logEl.innerHTML += "<div>✅ Save loaded successfully!</div>";
        setTimeout(launchGame, 800);
    }

    // ── Launch game screen ─────────────────────────────
    function launchGame() {
        showScreen("screen-game");
        buildRoster(state.suspects);

        // Build indict list ready
        const indictList = document.getElementById("indict-list");
        indictList.innerHTML = "";

        // Disable input until suspect selected
        document.getElementById("question-input").disabled = true;
        document.querySelector(".btn-ask").disabled = true;

        Audio.play("sfx-reveal");

        // Narrate intro with typewriter effect in dialogue
        const content = document.getElementById("dialogue-content");
        content.innerHTML = "";
        const detEntry = document.createElement("div");
        detEntry.className = "dialogue-entry";
        const textSpan = document.createElement("div");
        textSpan.className = "dialogue-detective";
        textSpan.style.maxWidth = "100%";
        textSpan.style.textAlign = "center";
        detEntry.innerHTML = `<div class="dialogue-label" style="text-align:center;">CASE SUMMARY</div>`;
        detEntry.appendChild(textSpan);
        content.appendChild(detEntry);

        setTimeout(() => {
            const introMsg = "Welcome, Detective. " + (state.summary || "Four suspects stand before you. Interrogate them carefully. Only one is guilty.");
            Speech.speak(introMsg, { rate: 0.82, pitch: 0.9 });
            typewriter(textSpan, introMsg, 25);
        }, 600);
    }

    function showMenu() {
        Audio.play("sfx-click");
        Speech.stop();
        state.currentSuspectIndex = null;
        state.suspects = [];
        state.summary = "";
        state.notes = [];

        // Reset overlays
        document.getElementById("overlay-casefile").classList.add("hidden");
        document.getElementById("overlay-indict").classList.add("hidden");
        document.getElementById("overlay-verdict").classList.add("hidden");

        showScreen("screen-menu");
    }

    // ── Init ───────────────────────────────────────────
    function init() {
        spawnParticles();

        // Start music on first user interaction
        document.addEventListener("click", () => {
            if (!state.musicStarted && document.getElementById("screen-game").classList.contains("active")) {
                Audio.startMusic();
            }
        }, { once: false });

        // Load voices for TTS
        if (window.speechSynthesis) {
            window.speechSynthesis.getVoices();
            window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
        }
    }

    // ── Public API ─────────────────────────────────────
    return {
        showMenu,
        showNewGame,
        showLoadGame,
        toggleCaseFile,
        showIndict,
        hideIndict,
        askQuestion,
        addNote,
        init,
        selectSuspect,
    };

})();

document.addEventListener("DOMContentLoaded", UI.init);