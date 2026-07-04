(function () {
    const root = document.documentElement;
    const toggleBtn = document.getElementById("themeToggleBtn");

    function applyTheme(theme) {
        root.setAttribute("data-theme", theme);
        if (toggleBtn) {
            toggleBtn.textContent = theme === "dark" ? "☀️" : "🌙";
        }
    }

    const saved = localStorage.getItem("chatspace-theme");
    const preferred = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    applyTheme(preferred);

    if (toggleBtn) {
        toggleBtn.addEventListener("click", function () {
            const current = root.getAttribute("data-theme");
            const next = current === "dark" ? "light" : "dark";
            applyTheme(next);
            localStorage.setItem("chatspace-theme", next);
        });
    }
})();
