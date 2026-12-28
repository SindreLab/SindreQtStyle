"""测试参数、缓存与还原契约；颜色及切换测试使用真实 QApplication。"""

from copy import deepcopy

import pytest
from sindreqtstyle._qt import PYQT5, QApplication, QPalette, Qt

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
        for role in (QPalette.ColorRole.Link, QPalette.ColorRole.LinkVisited):
            assert app.palette().color(role) == baseline[2].color(role)
        if PYQT5:
            assert app.palette().resolve() == baseline[2].resolve()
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
    if not PYQT5 and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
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


def test_committed_request_is_not_derived_from_the_palette(app):
    """默认、显式同色与工作台的未提交值不能混为一谈。"""
    from sindreqtstyle.theme.manager import current_request
    assert current_request() == {"theme": "native"}
    s.set_theme("modern", mode="light")
    assert current_request().get("accent") is None
    explicit = s.get_color("accent")
    s.set_theme("modern", mode="light", accent=explicit)
    request = current_request()
    assert request["accent"] == explicit
    request["accent"] = "#000000"
    assert current_request()["accent"] == explicit
    s.set_animation("mechanical")
    assert current_request()["accent"] == explicit


def test_native_backdrop_is_opt_in_not_a_synonym_for_glass(app):
    """不知道合成器能力时也可读取请求，不能把平台降级说成已显示。"""
    s.set_theme("premium", material="glass")
    assert s.get_theme()["backdrop"] == "none"
    s.set_theme("studio", material="flat", backdrop="mica")
    assert s.get_theme()["backdrop"] == "mica"
    with pytest.raises(ValueError):
        s.set_theme("premium", backdrop="blur-the-screen")
    assert s.get_theme()["backdrop"] == "mica"
    cfg = deepcopy(tokens.presets()["studio"])
    cfg["defaults"]["backdrop"] = "acrylic"
    with pytest.raises(ValueError):
        s.add_theme("implicit-system-effect", cfg)


def test_internal_notification_only_publishes_committed_requests(app):
    from sindreqtstyle.theme.manager import current_request, manager
    seen = []
    signal = manager().themeChanged
    def observer():
        seen.append((s.get_theme()["theme"], current_request().get("accent")))
    connection = signal.connect(observer)
    try:
        s.set_theme("modern", mode="light")
        accent = s.get_color("accent")
        assert seen == [("modern", None)]
        s.set_theme("modern", mode="light", accent=accent)
        s.set_theme("modern", mode="light", accent=accent)
        with pytest.raises(ValueError):
            s.set_theme("modern", accent="invalid")
        assert seen == [("modern", None), ("modern", accent)]
        s.set_theme("native")
        s.set_theme("native")
        assert seen[-1] == ("native", None)
        assert len(seen) == 3
    finally:
        signal.disconnect(connection)


@pytest.mark.parametrize("theme,material", [("modern", "elevated"), ("premium", "flat"), ("studio", "glass")])
def test_surface_grammar_follows_material_override_not_preset_name(theme, material):
    """业务可独立覆盖材质；预设名字不能固定圆角、键程或导航标识。"""
    _, t = tokens.resolve(theme, material=material, shadow="enhanced", mode="light",
                          system_mode="dark", system_font="Sans", accent="#614BC7")
    raised = material in {"elevated", "glass"}
    assert t["accent"] == "#614BC7"
    assert t["key_depth"] == 1
    assert (t["button_bottom"] - t["button_top"] > 0) == raised
    assert (t["panel_curve"] > 0) == raised
    assert t["select_marker"] == (2 if raised else 3)
    assert min(tokens.contrast(t["select_edge"], bg) for bg in (t["selected"], t["rail_surface"], t["surface"])) >= 3.18
    # 底边变薄时由控件内边距补齐；按下文字下沉，但是按钮和邻居不浮动。
    assert t["press_offset"] + 1 == t["button_top"] + t["button_bottom"] + t["key_depth"]



def test_premium_light_slider_outline_on_real_control_surfaces():
    """同一材质的浅底白芯应在常用面板及侧栏上都有辨识轮廓。"""
    _, t = tokens.resolve("premium", mode="light", system_mode="light", system_font="Sans")
    surfaces = ("window", "surface", "surface_alt", "rail_surface", "panel_surface", "thumb_core")
    assert all(tokens.contrast(t["thumb_rim"], t[role]) >= 3.1 for role in surfaces)


@pytest.mark.parametrize("theme", ("modern", "premium", "studio"))
@pytest.mark.parametrize("mode", ("light", "dark"))
def test_progress_fill_preserves_brand_and_rotated_text_headroom(theme, mode):
    """实际竖排字体需要余量，进度填充仍必须与轨道清楚区分。"""
    _, t = tokens.resolve(theme, mode=mode, system_mode=mode, system_font="Sans")
    assert tokens.contrast(t["progress_fill"], t["progress_track"]) >= 3.18
    assert tokens.contrast(t["progress_fill_ink"], t["progress_fill"]) >= 5.25
    if theme == "premium" and mode == "dark":
        assert t["accent"].upper() == "#99BDFF"
        assert tokens.contrast(t["progress_fill_ink"], t["progress_fill"]) >= 5.75


def test_previous_dark_blue_as_explicit_override():
    """原有的深蓝覆盖在新暗色背景上仍须保持文字可读。"""
    _, t = tokens.resolve("premium", mode="dark", accent="#3D6DE0", system_mode="dark", system_font="Sans")
    assert t["accent"].upper() == "#3D6DE0"
    assert tokens.contrast(t["progress_fill_ink"], t["progress_fill"]) >= 5.75
