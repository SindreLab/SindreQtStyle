"""测试参数、缓存与还原契约；颜色及切换测试使用真实 QApplication。"""

from copy import deepcopy

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

import sindreqtstyle as s
from sindreqtstyle.style import engine
from sindreqtstyle.theme import tokens


@pytest.fixture
def app():
    current = QApplication.instance() or QApplication([])
    s.set_theme("native")
    yield current
    s.set_theme("native")


def test_theme_input_is_validated_before_mutation(app):
    s.set_theme("studio", mode="dark")
    previous, qss, palette = s.get_theme(), app.styleSheet(), QPalette(app.palette())
    for opts in ({"accent": "red; color: white"}, {"density": "wide"}, {"font": 'bad"}'},
                 {"titlebar": 1}, {"material": "foo"}):
        with pytest.raises((ValueError, TypeError)):
            s.set_theme("modern", **opts)
        assert (s.get_theme(), app.styleSheet(), app.palette()) == (previous, qss, palette)


def test_custom_theme_and_override_are_isolated(app):
    from importlib.resources import files
    import json
    cfg = json.loads(files("sindreqtstyle.theme").joinpath("presets/modern.json").read_text("utf-8"))
    cfg["name"] = "test-ocean"
    cfg["dark"]["accent"] = "#44BBFF"
    try:
        s.add_theme("test-ocean", cfg)
        cfg["dark"]["accent"] = "#CC0000"
        s.set_theme("test-ocean", mode="dark")
        assert s.get_color("accent") == "#44BBFF"
        with pytest.raises(ValueError):
            s.add_theme("test-ocean", cfg)
        s.set_theme("test-ocean", mode="dark", accent="#FAFBFC", material="glass")
        assert s.get_color("accent_text") == "#000000"
        assert s.get_color("accent") == "#FAFBFC"
    finally:
        tokens.CUSTOM.pop("test-ocean", None)


def test_cache_bounded_and_no_stale_brand(app):
    base = dict(system_mode="light", system_font="Sans Serif", mode="light")
    for i in range(42):
        _, result = tokens.resolve("modern", **base, accent=f"#12{i:02X}7B")
        assert result["accent"] in engine.style_sheet(result)
    assert engine.render.cache_info().currsize <= 32
    assert engine.style_sheet(result) == engine.style_sheet(dict(result, unused_marker="unchanged"))


def test_native_restoration_keeps_custom_host_style_and_font(app):
    saved_sheet, saved_font, saved_palette = app.styleSheet(), app.font(), QPalette(app.palette())
    try:
        app.setStyleSheet("QLabel#hostStatus { color: #2468ac; }")
        baseline = app.styleSheet(), app.font(), QPalette(app.palette())
        for theme in ("premium", "studio", "modern"):
            s.set_theme(theme, font="Serif", titlebar=False)
        s.set_theme("native")
        assert app.styleSheet() == baseline[0]
        assert app.font().family() == baseline[1].family()
        assert app.palette().color(QPalette.ColorRole.Link) == baseline[2].color(QPalette.ColorRole.Link)
    finally:
        app.setStyleSheet(saved_sheet); app.setFont(saved_font); app.setPalette(saved_palette)


def test_system_overrides_and_custom_registration_validation(app):
    cfg = deepcopy(tokens.presets()["modern"])
    cfg.pop("name")
    cfg["light"]["window"] = 'red; background:url(file:///no)'
    with pytest.raises(ValueError):
        s.add_theme("bad-input", cfg)
    s.set_theme("modern", mode="system")
    previous = s.get_theme()
    s.set_animation("mechanical")
    assert s.get_theme() == {**previous, "animation": "mechanical"}
    if app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
        assert s.get_theme()["resolved_mode"] == "dark"

def test_brand_button_feedback_remains_legible_for_six_palettes():
    for name in ("modern", "premium", "studio"):
        for mode in ("light", "dark"):
            _, t = tokens.resolve(name, system_mode=mode, system_font="Sans", mode=mode)
            ink = tokens.luminance(t["accent_text"])
            for state in ("accent", "accent_hover", "accent_pressed"):
                bg = tokens.luminance(t[state])
                assert (max(ink, bg) + .05) / (min(ink, bg) + .05) >= 4.5, (name, mode, state)


def test_resetting_an_override_survives_a_preset_update(app):
    cfg = deepcopy(tokens.presets()["modern"])
    cfg["name"] = "reusable-theme"
    try:
        s.add_theme("reusable-theme", cfg)
        s.set_theme("reusable-theme", density="normal")
        s.set_theme("reusable-theme")  # 显示不变，但调用者已清除密度覆盖。
        cfg["defaults"]["density"] = "compact"
        s.add_theme("reusable-theme", cfg, replace=True)
        s.set_animation("none")
        assert s.get_theme()["density"] == "compact"
    finally:
        tokens.CUSTOM.pop("reusable-theme", None)
