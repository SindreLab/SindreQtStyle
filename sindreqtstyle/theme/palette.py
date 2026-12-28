"""使用原生 QPalette 角色作为各平台未覆盖控件的颜色后备。"""

from sindreqtstyle._qt import QColor, QPalette


def make_palette(base, tokens):
    """在原调色板的副本上修改颜色，绝不改写调用方的对象。"""
    palette = QPalette(base)
    role, group = QPalette.ColorRole, QPalette.ColorGroup
    mapping = dict(Window="window", WindowText="text", Base="field", AlternateBase="surface_alt",
                   ToolTipBase="surface", ToolTipText="text", Text="text", Button="button",
                   ButtonText="text", BrightText="accent_text", Light="surface", Midlight="hover",
                   Mid="border", Dark="pressed", Shadow="border", Highlight="selected",
                   HighlightedText="selected_text", Link="accent", LinkVisited="focus",
                   PlaceholderText="muted")
    if hasattr(role, "Accent"):
        mapping["Accent"] = "accent"
    for r, k in mapping.items():
        for g in (group.Active, group.Inactive, group.Disabled):
            token = k
            if g == group.Disabled:
                if r in {"WindowText", "Text", "ButtonText", "HighlightedText", "PlaceholderText"}:
                    token = "disabled_text"
                elif r in {"Base", "Button", "Highlight"}:
                    token = "disabled"
            palette.setColor(g, getattr(role, r), QColor(tokens[token]))
    return palette
