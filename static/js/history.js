/* ══════════════════════════════════════════
   history.js — Prediction history page
   ══════════════════════════════════════════ */

(function() {
    const listContainer = document.getElementById("history-list");
    const emptyState = document.getElementById("history-empty");
    const modal = document.getElementById("history-modal");
    const modalDisease = document.getElementById("modal-disease");
    const modalBody = document.getElementById("modal-body");
    const modalClose = document.getElementById("modal-close");

    async function loadHistory() {
        try {
            const res = await fetch("/api/history");
            const data = await res.json();
            const predictions = data.predictions || [];

            if (predictions.length === 0) {
                listContainer.style.display = "none";
                emptyState.style.display = "flex";
                return;
            }

            emptyState.style.display = "none";
            listContainer.style.display = "block";

            listContainer.innerHTML = predictions.map(p => `
                <div class="history-card">
                    <div class="history-card-left">
                        <div class="history-icon"><i class="fas fa-file-medical"></i></div>
                        <div class="history-info">
                            <h3>${p.disease}</h3>
                            <p class="history-symptoms">
                                ${p.symptoms.slice(0, 3).join(", ")}${p.symptoms.length > 3 ? ` +${p.symptoms.length - 3} more` : ""}
                            </p>
                            <span class="history-date">
                                <i class="fas fa-clock"></i> ${p.created_at}
                            </span>
                        </div>
                    </div>
                    <div class="history-card-right">
                        <button class="btn btn-sm btn-outline view-detail-btn" data-id="${p.id}">
                            <i class="fas fa-eye"></i> View
                        </button>
                        <button class="btn btn-sm btn-ghost text-danger delete-btn" data-id="${p.id}">
                            <i class="fas fa-trash-alt"></i>
                        </button>
                    </div>
                </div>
            `).join("");

            // View detail buttons
            listContainer.querySelectorAll(".view-detail-btn").forEach(btn => {
                btn.addEventListener("click", () => openDetail(btn.dataset.id));
            });

            // Delete buttons
            listContainer.querySelectorAll(".delete-btn").forEach(btn => {
                btn.addEventListener("click", async () => {
                    if (!confirm("Delete this prediction from history?")) return;
                    try {
                        await fetch(`/api/history/delete/${btn.dataset.id}`, { method: "DELETE" });
                        loadHistory();
                    } catch(e) {
                        alert("Failed to delete.");
                    }
                });
            });

        } catch(e) {
            listContainer.innerHTML = '<div class="error-state"><i class="fas fa-exclamation-triangle"></i><p>Failed to load history.</p></div>';
        }
    }

    async function openDetail(id) {
        try {
            const res = await fetch(`/api/prediction/${id}`);
            const p = await res.json();

            modalDisease.textContent = p.disease;

            // Flatten precautions
            let precautionItems = [];
            if (p.precautions && p.precautions.length > 0) {
                p.precautions.forEach(row => {
                    if (Array.isArray(row)) {
                        row.forEach(item => { if (item && item.trim()) precautionItems.push(item.trim()); });
                    } else if (row && row.trim()) {
                        precautionItems.push(row.trim());
                    }
                });
            }

            // Parse diets
            let dietItems = [];
            if (p.diets && p.diets.length > 0) {
                p.diets.forEach(d => {
                    if (typeof d === "string" && d.startsWith("[")) {
                        try { dietItems.push(...JSON.parse(d.replace(/'/g, '"'))); }
                        catch { dietItems.push(d); }
                    } else {
                        dietItems.push(d);
                    }
                });
            }

            // Similar diseases
            let similarHTML = "";
            if (p.similar_diseases && p.similar_diseases.length > 0) {
                similarHTML = `
                    <div class="modal-section">
                        <strong><i class="fas fa-diagram-project"></i> Similar Conditions:</strong>
                        <div class="modal-similar">
                            ${p.similar_diseases.map(s => `
                                <span class="similar-badge">${s.disease} (${s.confidence}%)</span>
                            `).join("")}
                        </div>
                    </div>
                `;
            }

            modalBody.innerHTML = `
                <div class="modal-section">
                    <strong><i class="fas fa-calendar"></i> Date:</strong>
                    <span>${p.created_at}</span>
                </div>

                <div class="modal-section">
                    <strong><i class="fas fa-thermometer-half"></i> Symptoms:</strong>
                    <div class="modal-tags">
                        ${p.symptoms.map(s => `<span class="modal-tag">${s}</span>`).join("")}
                    </div>
                </div>

                <div class="modal-section">
                    <strong><i class="fas fa-info-circle"></i> Description:</strong>
                    <p>${p.description || "No description available."}</p>
                </div>

                ${similarHTML}

                <div class="modal-section">
                    <strong><i class="fas fa-shield-alt"></i> Precautions:</strong>
                    <ul>${precautionItems.length > 0 ? precautionItems.map(x => `<li>${x}</li>`).join("") : "<li>N/A</li>"}</ul>
                </div>

                <div class="modal-section">
                    <strong><i class="fas fa-dumbbell"></i> Workouts:</strong>
                    <ul>${(p.workouts && p.workouts.length > 0) ? p.workouts.map(x => `<li>${x}</li>`).join("") : "<li>N/A</li>"}</ul>
                </div>

                <div class="modal-section">
                    <strong><i class="fas fa-utensils"></i> Diet:</strong>
                    <ul>${dietItems.length > 0 ? dietItems.map(x => `<li>${x}</li>`).join("") : "<li>N/A</li>"}</ul>
                </div>

                <div class="modal-actions">
                    <a href="/predict" class="btn btn-primary btn-sm">
                        <i class="fas fa-redo"></i> New Prediction
                    </a>
                </div>
            `;

            modal.style.display = "flex";

        } catch(e) {
            alert("Failed to load prediction details.");
        }
    }

    // Close modal
    modalClose?.addEventListener("click", () => { modal.style.display = "none"; });
    modal?.addEventListener("click", (e) => {
        if (e.target === modal) modal.style.display = "none";
    });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && modal.style.display === "flex") modal.style.display = "none";
    });

    loadHistory();
})();