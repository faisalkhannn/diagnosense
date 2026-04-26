/* ══════════════════════════════════════════
   predict.js — Symptom checker with Body Map + Custom Symptoms
   ══════════════════════════════════════════ */

(function() {
    let allSymptoms = [];
    let selectedSymptoms = [];      // {name: "headache", type: "known"} or {name: "leg pain", type: "custom"}
    let currentPredictionId = null;
    let currentResults = null;
    let highlightIdx = -1;
    let bodyMapData = {};

    // DOM
    const searchInput = document.getElementById("symptom-search");
    const dropdown = document.getElementById("autocomplete-dropdown");
    const selectedContainer = document.getElementById("selected-symptoms");
    const emptyState = document.getElementById("empty-state");
    const countBadge = document.getElementById("symptom-count");
    const clearAllBtn = document.getElementById("clear-all-btn");
    const toStep2Btn = document.getElementById("to-step-2-btn");
    const backBtn = document.getElementById("back-to-step-1");
    const predictBtn = document.getElementById("predict-btn");
    const newPredBtn = document.getElementById("new-prediction-btn");
    const reviewArea = document.getElementById("review-symptoms");
    const customNote = document.getElementById("custom-note");
    const errorBox = document.getElementById("error-box");
    const errorMsg = document.getElementById("error-msg");
    const customInput = document.getElementById("custom-symptom-input");
    const addCustomBtn = document.getElementById("add-custom-btn");
    const bodymapSymptoms = document.getElementById("bodymap-symptoms");

    // ── INIT ──
    async function init() {
        try {
            const [sympRes, bodyRes] = await Promise.all([
                fetch("/api/symptoms"),
                fetch("/api/bodymap")
            ]);
            const sympData = await sympRes.json();
            allSymptoms = sympData.symptoms || [];

            bodyMapData = await bodyRes.json();
            console.log(`Loaded ${allSymptoms.length} symptoms, ${Object.keys(bodyMapData).length} body parts`);
        } catch(e) {
            console.error("Failed to load data", e);
        }
    }
    init();

    // ══════════════════════════════════════
    // TAB SWITCHING
    // ══════════════════════════════════════
    document.querySelectorAll(".input-tab").forEach(tab => {
        tab.addEventListener("click", () => {
            document.querySelectorAll(".input-tab").forEach(t => t.classList.remove("active"));
            document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
            tab.classList.add("active");
            document.getElementById(tab.dataset.tab)?.classList.add("active");
        });
    });

    // ══════════════════════════════════════
    // SEARCH AUTOCOMPLETE (same as before)
    // ══════════════════════════════════════
    searchInput?.addEventListener("input", () => {
        const q = searchInput.value.trim().toLowerCase();
        highlightIdx = -1;
        if (q.length === 0) { closeDropdown(); return; }

        const selectedNames = selectedSymptoms.map(s => s.name.toLowerCase());
        const starts = allSymptoms.filter(s => s.toLowerCase().startsWith(q) && !selectedNames.includes(s.toLowerCase()));
        const includes = allSymptoms.filter(s => !s.toLowerCase().startsWith(q) && s.toLowerCase().includes(q) && !selectedNames.includes(s.toLowerCase()));
        const matches = [...starts, ...includes].slice(0, 25);

        if (matches.length === 0) {
            // Show option to add as custom
            dropdown.innerHTML = `
                <div class="ac-item ac-custom" data-custom="true">
                    <i class="fas fa-plus"></i> Add "<strong>${q}</strong>" as custom symptom
                </div>
            `;
            dropdown.classList.add("open");
            dropdown.querySelector(".ac-custom")?.addEventListener("click", () => {
                addSymptom(q, "custom");
                searchInput.value = "";
                closeDropdown();
            });
            return;
        }

        dropdown.innerHTML = matches.map((s, i) => {
            const idx = s.toLowerCase().indexOf(q);
            const html = s.slice(0, idx) + `<mark>${s.slice(idx, idx + q.length)}</mark>` + s.slice(idx + q.length);
            return `<div class="ac-item" data-idx="${i}">${html}</div>`;
        }).join("");

        // Add "add as custom" option at the bottom
        dropdown.innerHTML += `
            <div class="ac-divider"></div>
            <div class="ac-item ac-custom" data-custom="true">
                <i class="fas fa-plus"></i> Add "<strong>${q}</strong>" as custom symptom
            </div>
        `;

        dropdown.classList.add("open");

        dropdown.querySelectorAll(".ac-item:not(.ac-custom)").forEach(el => {
            el.addEventListener("click", () => {
                addSymptom(matches[parseInt(el.dataset.idx)], "known");
                searchInput.value = "";
                closeDropdown();
                searchInput.focus();
            });
        });
        dropdown.querySelector(".ac-custom")?.addEventListener("click", () => {
            addSymptom(q, "custom");
            searchInput.value = "";
            closeDropdown();
            searchInput.focus();
        });
    });

    searchInput?.addEventListener("keydown", (e) => {
        const items = dropdown.querySelectorAll(".ac-item");
        if (!items.length) return;
        if (e.key === "ArrowDown") { e.preventDefault(); highlightIdx = Math.min(highlightIdx + 1, items.length - 1); updateHL(items); }
        else if (e.key === "ArrowUp") { e.preventDefault(); highlightIdx = Math.max(highlightIdx - 1, 0); updateHL(items); }
        else if (e.key === "Enter") { e.preventDefault(); if (highlightIdx >= 0) items[highlightIdx].click(); }
        else if (e.key === "Escape") closeDropdown();
    });

    function updateHL(items) {
        items.forEach(el => el.classList.remove("highlighted"));
        if (highlightIdx >= 0) { items[highlightIdx].classList.add("highlighted"); items[highlightIdx].scrollIntoView({ block: "nearest" }); }
    }

    function closeDropdown() { dropdown.classList.remove("open"); dropdown.innerHTML = ""; highlightIdx = -1; }
    document.addEventListener("click", (e) => { if (!e.target.closest(".search-wrapper")) closeDropdown(); });

    // ══════════════════════════════════════
    // BODY MAP
    // ══════════════════════════════════════
    document.querySelectorAll(".body-part").forEach(part => {
        part.addEventListener("click", (e) => {
            e.stopPropagation();
            const partName = part.dataset.part;
            if (!partName || !bodyMapData[partName]) return;

            // Highlight active part
            document.querySelectorAll(".body-part").forEach(p => p.classList.remove("active"));
            part.classList.add("active");
            // For arms/legs (duplicate parts), highlight all with same data-part
            document.querySelectorAll(`.body-part[data-part="${partName}"]`).forEach(p => p.classList.add("active"));

            // Show symptoms for this body part
            const partData = bodyMapData[partName];
            const selectedNames = selectedSymptoms.map(s => s.name.toLowerCase());

            bodymapSymptoms.innerHTML = `
                <div class="bodymap-part-header">
                    <h4>${partData.label}</h4>
                    <p>Click symptoms to add them</p>
                </div>
                <div class="bodymap-symptom-list">
                    ${partData.symptoms.map(s => {
                        const isSelected = selectedNames.includes(s.toLowerCase());
                        return `
                            <button class="bodymap-symptom-btn ${isSelected ? 'selected' : ''}" 
                                    data-symptom="${s}" 
                                    ${isSelected ? 'disabled' : ''}>
                                <i class="fas ${isSelected ? 'fa-check-circle' : 'fa-plus-circle'}"></i>
                                ${s}
                            </button>
                        `;
                    }).join("")}
                </div>
            `;

            // Bind click events
            bodymapSymptoms.querySelectorAll(".bodymap-symptom-btn:not(.selected)").forEach(btn => {
                btn.addEventListener("click", () => {
                    addSymptom(btn.dataset.symptom, "known");
                    btn.classList.add("selected");
                    btn.disabled = true;
                    btn.querySelector("i").className = "fas fa-check-circle";
                });
            });
        });
    });

    // ══════════════════════════════════════
    // CUSTOM SYMPTOMS
    // ══════════════════════════════════════
    function addCustomSymptom() {
        const val = customInput.value.trim();
        if (!val) return;
        addSymptom(val, "custom");
        customInput.value = "";
        customInput.focus();
    }

    addCustomBtn?.addEventListener("click", addCustomSymptom);
    customInput?.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); addCustomSymptom(); }
    });

    // ══════════════════════════════════════
    // ADD / REMOVE SYMPTOMS (unified)
    // ══════════════════════════════════════
    function addSymptom(name, type) {
        // type = "known" or "custom"
        const normalized = name.trim().toLowerCase();
        if (selectedSymptoms.find(s => s.name.toLowerCase() === normalized)) return;

        selectedSymptoms.push({ name: name.trim(), type: type });
        renderSelected();
    }

    function removeSymptom(name) {
        selectedSymptoms = selectedSymptoms.filter(s => s.name.toLowerCase() !== name.toLowerCase());
        renderSelected();
    }

    function renderSelected() {
        if (selectedSymptoms.length === 0) {
            emptyState.style.display = "flex";
            clearAllBtn.style.display = "none";
            toStep2Btn.disabled = true;
            countBadge.textContent = "0";
            selectedContainer.querySelectorAll(".symptom-tag").forEach(el => el.remove());
            return;
        }

        emptyState.style.display = "none";
        clearAllBtn.style.display = "inline-flex";
        toStep2Btn.disabled = false;
        countBadge.textContent = selectedSymptoms.length;

        selectedContainer.querySelectorAll(".symptom-tag").forEach(el => el.remove());

        selectedSymptoms.forEach(s => {
            const tag = document.createElement("div");
            tag.className = `symptom-tag ${s.type === 'custom' ? 'custom-tag' : ''}`;
            tag.innerHTML = `
                ${s.type === 'custom' ? '<span class="tag-badge">custom</span>' : ''}
                <span>${s.name}</span>
                <button class="tag-remove" title="Remove"><i class="fas fa-times"></i></button>
            `;
            tag.querySelector(".tag-remove").addEventListener("click", () => removeSymptom(s.name));
            selectedContainer.appendChild(tag);
        });
    }

    clearAllBtn?.addEventListener("click", () => { selectedSymptoms = []; renderSelected(); });

    // ══════════════════════════════════════
    // STEP NAVIGATION
    // ══════════════════════════════════════
    function showStep(num) {
        document.querySelectorAll(".step-panel").forEach(p => p.classList.remove("active"));
        document.querySelectorAll(".steps-indicator .step").forEach(s => s.classList.remove("active", "done"));

        const panel = document.getElementById(num === "loading" ? "loading-panel" : `step-${num}`);
        if (panel) panel.classList.add("active");

        document.querySelectorAll(".steps-indicator .step").forEach(s => {
            const stepNum = parseInt(s.dataset.step);
            if (num === "loading") {
                if (stepNum <= 2) s.classList.add("done");
            } else {
                if (stepNum < num) s.classList.add("done");
                if (stepNum <= num) s.classList.add("active");
            }
        });
    }

    toStep2Btn?.addEventListener("click", () => {
        const knownSymptoms = selectedSymptoms.filter(s => s.type === "known");
        const customSymptomsList = selectedSymptoms.filter(s => s.type === "custom");

        reviewArea.innerHTML = selectedSymptoms.map(s => `
            <div class="review-tag ${s.type === 'custom' ? 'review-custom' : ''}">
                <i class="fas ${s.type === 'custom' ? 'fa-pen' : 'fa-check-circle'}"></i>
                ${s.name}
                ${s.type === 'custom' ? '<span class="review-badge">custom</span>' : ''}
            </div>
        `).join("");

        // Show note if there are custom symptoms
        if (customSymptomsList.length > 0 && knownSymptoms.length === 0) {
            customNote.style.display = "flex";
            customNote.querySelector("span").textContent =
                "⚠️ You only have custom symptoms. Please add at least one symptom from the search or body map for the AI to make a prediction.";
            predictBtn.disabled = true;
        } else if (customSymptomsList.length > 0) {
            customNote.style.display = "flex";
            customNote.querySelector("span").textContent =
                `${customSymptomsList.length} custom symptom(s) will be noted in your report. The AI prediction will be based on the ${knownSymptoms.length} recognized symptom(s).`;
            predictBtn.disabled = false;
        } else {
            customNote.style.display = "none";
            predictBtn.disabled = false;
        }

        showStep(2);
    });

    backBtn?.addEventListener("click", () => showStep(1));

    newPredBtn?.addEventListener("click", () => {
        selectedSymptoms = [];
        renderSelected();
        showStep(1);
        errorBox.style.display = "none";
    });

    // ══════════════════════════════════════
    // PREDICT
    // ══════════════════════════════════════
    predictBtn?.addEventListener("click", async () => {
        showStep("loading");
        errorBox.style.display = "none";

        // Prepare symptoms — mark custom ones with [CUSTOM] prefix
        const symptomsToSend = selectedSymptoms.map(s =>
            s.type === "custom" ? `[CUSTOM]${s.name}` : s.name
        );

        try {
            const res = await fetch("/api/predict", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ symptoms: symptomsToSend })
            });
            const data = await res.json();

            if (!res.ok) throw new Error(data.error || "Prediction failed.");

            currentPredictionId = data.prediction_id;
            currentResults = data;
            renderResults(data);
            showStep(3);
        } catch (err) {
            showStep(2);
            errorMsg.textContent = err.message;
            errorBox.style.display = "flex";
        }
    });

    // ══════════════════════════════════════
    // RENDER RESULTS
    // ══════════════════════════════════════
    function renderResults(data) {
        document.getElementById("result-disease-name").textContent = data.disease || "Unknown";
        document.getElementById("result-description").textContent = data.description?.[0] || "No description available.";

        // Prediction note
        const noteEl = document.getElementById("prediction-note");
        const noteText = document.getElementById("prediction-note-text");
        if (data.note) {
            noteEl.style.display = "flex";
            noteText.textContent = data.note;
        } else {
            noteEl.style.display = "none";
        }

        // Similar diseases
        const simCard = document.getElementById("similar-diseases-card");
        const simList = document.getElementById("similar-list");
        if (data.similar_diseases && data.similar_diseases.length > 0) {
            simCard.style.display = "block";
            simList.innerHTML = data.similar_diseases.map(s =>
                `<div class="similar-item">
                    <span class="similar-name">${s.disease}</span>
                    <span class="similar-conf">${s.confidence}% match</span>
                </div>`
            ).join("");
        } else {
            simCard.style.display = "none";
        }

        // Precautions
        renderRecList("precautions-list", data.precautions, "precaution");
        renderRecListSimple("workout-list", data.workout || [], "workout");

        // Diet
        const dietItems = data.diet || [];
        const parsedDiet = [];
        dietItems.forEach(d => {
            if (typeof d === "string" && d.startsWith("[")) {
                try { parsedDiet.push(...JSON.parse(d.replace(/'/g, '"'))); } catch { parsedDiet.push(d); }
            } else { parsedDiet.push(d); }
        });
        renderRecListSimple("diet-list", parsedDiet, "diet");
    }

    function renderRecList(containerId, items, category) {
        const ul = document.getElementById(containerId);
        ul.innerHTML = "";
        if (!items || items.length === 0) {
            ul.innerHTML = "<li class='rec-item empty'>No data available</li>";
            return;
        }
        items.forEach(row => {
            const arr = Array.isArray(row) ? row : [row];
            arr.forEach(text => {
                if (!text || !text.toString().trim()) return;
                const li = document.createElement("li");
                li.className = "rec-item clickable";
                li.innerHTML = `<span>${text}</span><i class="fas fa-arrow-right"></i>`;
                li.addEventListener("click", () => {
                    window.location.href = `/recommendation/${currentPredictionId}/${category}/0?rec=${encodeURIComponent(text)}`;
                });
                ul.appendChild(li);
            });
        });
    }

    function renderRecListSimple(containerId, items, category) {
        const ul = document.getElementById(containerId);
        ul.innerHTML = "";
        if (!items || items.length === 0) {
            ul.innerHTML = "<li class='rec-item empty'>No data available</li>";
            return;
        }
        items.forEach(text => {
            if (!text || !text.toString().trim()) return;
            const li = document.createElement("li");
            li.className = "rec-item clickable";
            li.innerHTML = `<span>${text.toString().trim()}</span><i class="fas fa-arrow-right"></i>`;
            li.addEventListener("click", () => {
                window.location.href = `/recommendation/${currentPredictionId}/${category}/0?rec=${encodeURIComponent(text)}`;
            });
            ul.appendChild(li);
        });
    }

    // PDF Export
    document.getElementById("export-pdf-btn")?.addEventListener("click", () => {
        if (!currentResults) return;
        if (typeof window.exportPDF === "function") {
            window.exportPDF(currentResults, selectedSymptoms.map(s => s.name));
        }
    });

})();