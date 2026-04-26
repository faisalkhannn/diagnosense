/* ══════════════════════════════════════════
   tracker.js — Health tracker dashboard
   ══════════════════════════════════════════ */

(function() {
    const listContainer = document.getElementById("tracker-list");
    const emptyState = document.getElementById("tracker-empty");

    async function loadTracker() {
        try {
            const res = await fetch("/api/tracker/items");
            const data = await res.json();
            const items = data.items || [];

            if (items.length === 0) {
                listContainer.style.display = "none";
                emptyState.style.display = "flex";
                updateStats(items);
                return;
            }

            emptyState.style.display = "none";
            listContainer.style.display = "block";
            updateStats(items);

            listContainer.innerHTML = items.map(item => {
                const streakEmoji = item.streak >= 7 ? "🔥" : item.streak >= 3 ? "⚡" : "💪";
                const categoryIcon = item.category === "workout" ? "fa-dumbbell" :
                                     item.category === "diet" ? "fa-utensils" :
                                     item.category === "precaution" ? "fa-shield-alt" : "fa-heart";
                const categoryColor = item.category === "workout" ? "green" :
                                      item.category === "diet" ? "orange" :
                                      item.category === "precaution" ? "blue" : "purple";

                // Build calendar heatmap (last 28 days)
                let calendarHTML = "";
                const today = new Date();
                for (let i = 27; i >= 0; i--) {
                    const d = new Date(today);
                    d.setDate(d.getDate() - i);
                    const dateStr = d.toISOString().split("T")[0];
                    const done = item.check_in_history[dateStr] ? "filled" : "";
                    const isToday = i === 0 ? "today" : "";
                    calendarHTML += `<div class="cal-day ${done} ${isToday}" title="${dateStr}"></div>`;
                }

                return `
                <div class="tracker-card">
                    <div class="tracker-card-top">
                        <div class="tracker-info">
                            <div class="tracker-icon ${categoryColor}"><i class="fas ${categoryIcon}"></i></div>
                            <div>
                                <h3>${item.recommendation_text}</h3>
                                <span class="tracker-meta">${item.category} · ${item.tracking_unit} · Since ${item.created_at}</span>
                            </div>
                        </div>
                        <button class="btn btn-sm btn-ghost text-danger remove-tracker-btn" data-id="${item.id}" title="Remove">
                            <i class="fas fa-trash-alt"></i>
                        </button>
                    </div>

                    <div class="tracker-card-body">
                        <div class="tracker-metrics">
                            <div class="metric">
                                <span class="metric-value">${streakEmoji} ${item.streak}</span>
                                <span class="metric-label">Day Streak</span>
                            </div>
                            <div class="metric">
                                <span class="metric-value">${item.week_completion}%</span>
                                <span class="metric-label">This Week</span>
                            </div>
                            <div class="metric">
                                <span class="metric-value">${item.daily_target}</span>
                                <span class="metric-label">Daily Target</span>
                            </div>
                        </div>

                        <div class="tracker-calendar">
                            <span class="cal-label">Last 28 days</span>
                            <div class="cal-grid">${calendarHTML}</div>
                        </div>
                    </div>

                    <div class="tracker-card-bottom">
                        ${item.checked_today
                            ? `<button class="btn btn-success btn-sm checkin-btn checked" data-id="${item.id}" data-action="undo">
                                <i class="fas fa-check"></i> Done Today
                               </button>`
                            : `<button class="btn btn-primary btn-sm checkin-btn" data-id="${item.id}" data-action="checkin">
                                <i class="fas fa-plus"></i> Check In Today
                               </button>`
                        }
                    </div>
                </div>
                `;
            }).join("");

            // Bind events
            listContainer.querySelectorAll(".checkin-btn").forEach(btn => {
                btn.addEventListener("click", async () => {
                    const id = btn.dataset.id;
                    const action = btn.dataset.action;
                    const url = action === "checkin" ? "/api/tracker/checkin" : "/api/tracker/undo-checkin";

                    btn.disabled = true;
                    await fetch(url, {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({tracker_id: parseInt(id), value: 1})
                    });
                    loadTracker();  // Refresh
                });
            });

            listContainer.querySelectorAll(".remove-tracker-btn").forEach(btn => {
                btn.addEventListener("click", async () => {
                    if (!confirm("Remove this item from your tracker?")) return;
                    await fetch("/api/tracker/remove", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({tracker_id: parseInt(btn.dataset.id)})
                    });
                    loadTracker();
                });
            });

        } catch(e) {
            listContainer.innerHTML = '<div class="error-state"><p>Failed to load tracker data.</p></div>';
        }
    }

    function updateStats(items) {
        document.getElementById("active-goals").textContent = items.length;
        document.getElementById("today-done").textContent = items.filter(i => i.checked_today).length;
        document.getElementById("best-streak").textContent = items.length > 0 ? Math.max(...items.map(i => i.streak)) : 0;
        const avgWeek = items.length > 0 ? Math.round(items.reduce((s,i) => s + i.week_completion, 0) / items.length) : 0;
        document.getElementById("week-avg").textContent = avgWeek + "%";
    }

    loadTracker();
})();