(() => {
  document.documentElement.dataset.prototypeReady = "true";
  const views = [...document.querySelectorAll("[data-view]")];
  const flowButtons = [...document.querySelectorAll(".flow-step")];

  function showView(name, scrollToTop = true) {
    views.forEach((view) => view.classList.toggle("active", view.dataset.view === name));
    flowButtons.forEach((button) => button.classList.toggle("active", button.dataset.viewTarget === name));
    if (scrollToTop) window.scrollTo({ top: 0, behavior: "smooth" });
  }

  document.querySelectorAll("[data-view-target]").forEach((button) => {
    button.addEventListener("click", (event) => {
      const target = button.dataset.viewTarget;
      if (!target) return;
      event.preventDefault();
      showView(target);
      const href = button.getAttribute("href");
      if (href && href.startsWith("#")) requestAnimationFrame(() => document.querySelector(href)?.scrollIntoView());
    });
  });

  document.querySelectorAll("[data-input-mode]").forEach((button) => {
    button.addEventListener("click", () => {
      const mode = button.dataset.inputMode;
      document.querySelectorAll("[data-input-mode]").forEach((tab) => {
        const active = tab === button;
        tab.classList.toggle("active", active);
        tab.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll("[data-input-panel]").forEach((panel) => {
        panel.style.display = panel.dataset.inputPanel === mode ? "block" : "none";
      });
    });
  });

  document.querySelectorAll(".preset-card").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".preset-card").forEach((card) => {
        const active = card === button;
        card.classList.toggle("active", active);
        card.setAttribute("aria-pressed", String(active));
      });
    });
  });

  document.querySelectorAll("[data-role]").forEach((button) => {
    button.addEventListener("click", () => {
      const role = button.dataset.role;
      document.querySelectorAll("[data-role]").forEach((tab) => tab.classList.toggle("active", tab === button));
      document.querySelectorAll("[data-role-content]").forEach((panel) => panel.classList.toggle("active", panel.dataset.roleContent === role));
    });
  });

  document.querySelectorAll("[data-scroll-target]").forEach((button) => {
    button.addEventListener("click", () => document.getElementById(button.dataset.scrollTarget)?.scrollIntoView({ behavior: "smooth" }));
  });
})();
