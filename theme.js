// Classic script, loaded in <head> before the stylesheet so the first paint
// already has the right theme. Only an explicit light or dark choice is saved.
(() => {
  const key = "measure-twice-theme";
  const explicit = value => value === "light" || value === "dark";
  const osDark = matchMedia("(prefers-color-scheme: dark)");
  let preference = "system";

  // Storage can be blocked by browser settings; the page still works without it.
  try {
    const saved = localStorage.getItem(key);
    if (explicit(saved)) preference = saved;
  } catch {}

  function apply() {
    document.documentElement.dataset.theme = explicit(preference) ? preference : osDark.matches ? "dark" : "light";
  }

  apply();
  osDark.addEventListener("change", apply);

  document.addEventListener("DOMContentLoaded", () => {
    const select = document.getElementById("theme-select");
    if (!select) return;
    select.value = preference;
    select.addEventListener("change", () => {
      preference = explicit(select.value) ? select.value : "system";
      apply();
      try {
        if (explicit(preference)) localStorage.setItem(key, preference);
        else localStorage.removeItem(key);
      } catch {}
    });
  });
})();
