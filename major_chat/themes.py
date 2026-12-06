"""Colour themes. Each maps semantic names to colours; the app builds one prompt_toolkit Style from it."""
THEMES = {
    #            background  text       dim        faint      accent     reasoning  menu_bg    menu_sel_bg menu_sel_fg
    "noir":     ("#000000", "#f2f2f2", "#8a8a8a", "#4d4d4d", "#ffffff", "#9a9a9a", "#101010", "#ffffff", "#000000"),
    "paper":    ("#f6f4ee", "#1d1d1d", "#6b6b6b", "#b4b0a6", "#000000", "#5e5e5e", "#e9e6dd", "#1d1d1d", "#f6f4ee"),
    "amber":    ("#0b0700", "#ffb000", "#b37a00", "#5c3f00", "#ffd24d", "#cc8c00", "#1a1100", "#ffb000", "#0b0700"),
    "matrix":   ("#000a02", "#39ff7a", "#1f9a4a", "#0f4a24", "#b6ffcb", "#2bc860", "#021407", "#39ff7a", "#000a02"),
    "ocean":    ("#06121f", "#d7ecff", "#6f93b3", "#2f4a63", "#7cc4ff", "#8fb2cf", "#0b1e33", "#7cc4ff", "#06121f"),
    "dusk":     ("#120a1c", "#eadcff", "#9a86b8", "#473a5c", "#c9a3ff", "#a893c9", "#1b1128", "#c9a3ff", "#120a1c"),
}
ORDER = list(THEMES)
DESCRIPTIONS = {"noir": "black and white (default)", "paper": "light, warm paper", "amber": "amber phosphor terminal", "matrix": "green on black",
                "ocean": "deep blue", "dusk": "soft purple"}


def style_dict(name):
    name = "noir" if name == "major" else name          # the default used to be called "major"
    bg, fg, dim, faint, acc, reas, mbg, msel_bg, msel_fg = THEMES.get(name, THEMES["noir"])
    return {"": f"{fg} bg:{bg}", "root": f"{fg} bg:{bg}", "dim": dim, "faint": faint, "accent": f"bold {acc}", "user": f"bold {acc}", "bot": fg, "reason": f"italic {reas}",
            "reasonbar": faint, "err": "#ff6b6b", "hr": faint,
            "menu": f"{fg} bg:{mbg}", "menu.sel": f"{msel_fg} bg:{msel_bg}", "menu.dim": f"{dim} bg:{mbg}", "menu.title": f"bold {acc} bg:{mbg}",
            "completion-menu": f"bg:{mbg} {fg}", "completion-menu.completion": f"bg:{mbg} {fg}", "completion-menu.completion.current": f"bg:{msel_bg} {msel_fg}",
            "completion-menu.meta.completion": f"bg:{mbg} {dim}", "completion-menu.meta.completion.current": f"bg:{msel_bg} {msel_fg}",
            "scrollbar.background": f"bg:{mbg}", "scrollbar.button": f"bg:{faint}"}
