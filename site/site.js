(() => {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const tr = document.documentElement.lang === "tr";
  const t = (en, turkish) => tr ? turkish : en;
  const icon = (el, id) => el.querySelector("use").setAttribute("href", "#" + id);

  const nav = $("#navigation");
  const menu = $("#menu");
  function toggleNav(open) {
    nav.classList.toggle("open", open);
    menu.setAttribute("aria-expanded", String(open));
    icon(menu, open ? "close" : "navbars");
    if (open) nav.querySelector("a").focus({preventScroll: true});
  }
  menu.addEventListener("click", () => toggleNav(!nav.classList.contains("open")));
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && nav.classList.contains("open")) {
      toggleNav(false);
      menu.focus();
    }
  });
  document.addEventListener("click", e => {
    if (nav.classList.contains("open") && !menu.contains(e.target)) toggleNav(false);
  });
  document.addEventListener("focusin", e => {
    if (nav.classList.contains("open") && !e.target.closest("header")) toggleNav(false);
  });
  matchMedia("(max-width: 850px)").addEventListener("change", () => toggleNav(false));
  const language = $(".language");
  const other = language.pathname;
  function localLink() {
    language.href = other + (["#install", "#method", "#demo"].includes(location.hash) ? location.hash : "");
  }
  localLink();
  addEventListener("hashchange", localLink);

  function controls(key, apply) {
    const choices = Array.from(document.querySelectorAll("[data-" + key + "]"));
    function change(next) {
      choices.forEach(btn => btn.setAttribute("aria-pressed", String(btn.dataset[key] === next)));
      apply(next);
    }
    for (const btn of choices) btn.addEventListener("click", () => change(btn.dataset[key]));
    return change;
  }

  const release = $("#release");
  controls("mode", next => {
    release.hidden = next !== "release";
    $("#traffic").hidden = next !== "traffic";
  });

  const compare = $("#compare");
  const setView = controls("view", view => {
    const fixed = view === "after";
    release.classList.toggle("after", fixed);
    $("#issues").textContent = fixed ? "0" : "8";
    compare.firstChild.nodeValue = (fixed ? t("Show original", "İlk hali gör") : t("Show fixes", "Düzeltmeleri gör")) + " ";
    $("#announcement").textContent = $(fixed ? ".fixed" : ".prior").innerText;
  });
  compare.addEventListener("click", () => setView(release.classList.contains("after") ? "before" : "after"));

  const copy = $("#copy");
  const cmd = $("#cmd");
  const feedback = $(".feedback");
  let timer;
  function resetCopy() {
    clearTimeout(timer);
    feedback.textContent = "";
    icon(copy, "sheets");
  }
  const command = next => "npx skills add ufodia/indexweft -s indexweft -g -a " + next + " --copy";
  controls("agent", next => {
    resetCopy();
    cmd.textContent = command(next);
    $("#invoke").textContent = next === "codex" ? "$indexweft" : "/indexweft";
  });
  copy.addEventListener("click", async () => {
    resetCopy();
    const value = cmd.textContent;
    try {
      await navigator.clipboard.writeText(value);
      if (value !== cmd.textContent) return;
      icon(copy, "tick");
      feedback.textContent = t("Command copied", "Komut kopyalandı");
      timer = setTimeout(resetCopy, 3200);
    } catch {
      cmd.focus();
      const range = document.createRange();
      range.selectNodeContents(cmd);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      feedback.textContent = t("Copy the selected text manually.", "Seçili metni elle kopyalayın.");
    }
  });
})();
