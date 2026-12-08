// The rounded look (css/soft.css) is on for the accounts listed here, who can switch back in Settings; everyone else gets the standard site.
// Runs in <head>, before anything is painted. It is only a look: it reads the signed-in name that the chat keeps in this browser, and unlocks nothing.
window.majorTheme = (set) => {                       // set: "new" | "classic" to change it; returns { allowed, look }
  let u = "", look = "new";
  try {
    if (set) localStorage.setItem("major.look", set);
    u = localStorage.getItem("major.token") ? localStorage.getItem("major.user") || "" : "";
    look = localStorage.getItem("major.look") || "new";
  } catch { look = set || look; /* storage blocked: standard look */ }
  const allowed = ["yixuan"].includes(u.toLowerCase());
  document.documentElement.classList.toggle("soft", allowed && look !== "classic");
  return { allowed, look };
};
window.majorTheme();
