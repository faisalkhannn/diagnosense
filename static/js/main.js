/* ══════════════════════════════════════════
   main.js — Global utilities
   ══════════════════════════════════════════ */

// ── DARK MODE TOGGLE ──
(function() {
    const toggle = document.getElementById("theme-toggle");
    const icon = document.getElementById("theme-icon");
    const html = document.documentElement;

    const saved = localStorage.getItem("theme") || "light";
    html.setAttribute("data-theme", saved);
    updateIcon(saved);

    toggle?.addEventListener("click", () => {
        const current = html.getAttribute("data-theme");
        const next = current === "light" ? "dark" : "light";
        html.setAttribute("data-theme", next);
        localStorage.setItem("theme", next);
        updateIcon(next);
    });

    function updateIcon(theme) {
        if (!icon) return;
        icon.className = theme === "dark" ? "fas fa-sun" : "fas fa-moon";
    }
})();

// ── USER DROPDOWN ──
(function() {
    const btn = document.getElementById("user-btn");
    const dropdown = document.getElementById("user-dropdown");
    if (!btn || !dropdown) return;

    btn.addEventListener("click", (e) => {
        e.stopPropagation();
        dropdown.classList.toggle("open");
    });
    document.addEventListener("click", () => dropdown.classList.remove("open"));
})();

// ── MOBILE MENU ──
(function() {
    const btn = document.getElementById("mobile-menu-btn");
    const links = document.getElementById("nav-links");
    if (!btn || !links) return;

    btn.addEventListener("click", () => links.classList.toggle("mobile-open"));
})();

// ── AUTO-DISMISS FLASH ──
(function() {
    const flashes = document.querySelectorAll(".flash-msg");
    flashes.forEach(f => {
        setTimeout(() => {
            f.style.opacity = "0";
            f.style.transform = "translateY(-10px)";
            setTimeout(() => f.remove(), 300);
        }, 4000);
    });
})();

// ── NAVBAR SCROLL EFFECT ──
(function() {
    const nav = document.getElementById("navbar");
    if (!nav) return;
    window.addEventListener("scroll", () => {
        nav.classList.toggle("scrolled", window.scrollY > 20);
    });
})();