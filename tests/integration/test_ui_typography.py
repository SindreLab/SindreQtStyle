"""在真实 Qt 排版器中核对简中 UI、显式选择与原生还原，不以字体家族名冒充字形证据。"""

import pytest
from PySide6.QtCore import QLocale
from PySide6.QtGui import QFont, QFontDatabase, QRawFont, QTextLayout
from PySide6.QtWidgets import QApplication, QLabel

from sindreqtstyle import get_theme, set_theme
from sindreqtstyle.theme import manager as theme_manager


@pytest.fixture
def host():
    app = QApplication.instance() or QApplication([])
    set_theme("native")
    locale, original = QLocale(), QFont(app.font())
    try:
        # 与实际新建的 QApplication 相同，不让进程内其他用例的自选字体干扰。
        app.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
        yield app
    finally:
        set_theme("native")
        QLocale.setDefault(locale)
        app.setFont(original)


def glyph_runs(label, text):
    layout = QTextLayout(text, label.font(), label)
    layout.beginLayout()
    line = layout.createLine()
    line.setLineWidth(3000)
    layout.endLayout()
    return list(layout.glyphRuns(0, len(text), QTextLayout.GlyphRunRetrievalFlag.RetrieveAll))


@pytest.mark.parametrize("locale", ["zh_CN", "zh_SG"])
def test_chinese_paragraph_uses_one_installed_face(host, locale):
    QLocale.setDefault(QLocale(locale))
    family = theme_manager.installed_simplified_sans()
    cocoa = host.platformName() == "cocoa"
    if not family and not cocoa:
        pytest.skip("此环境没有通过字形探测的简中 UI 无衬线，无法实测字体一致性")
    baseline = QFont(host.font())
    # 除了发生过混排的六字标题，还测业务正文与粗体。原生 QWidget 不要求换类。
    for preset in ("modern", "premium", "studio"):
        set_theme(preset, titlebar=False)
        if cocoa:
            # Cocoa 系统字体及其简中回退可能有不同的内部族名；请求名称不是物理字体。
            assert host.font() == baseline, (locale, baseline.families(), host.font().families())
        else:
            assert get_theme()["font"] == family, (locale, family, get_theme()["font"])
        for bold in (False, True):
            label = QLabel()
            font = QFont(label.font())
            font.setBold(bold)
            label.setFont(font)
            for text in ("定位法兰检验", "装配工艺流程及检测结果，请核对零件编号后保存。",
                         "简体中文输入框中可以按牙位选择输出并调整参数"):
                runs = glyph_runs(label, text)
                assert runs and all(r.rawFont().isValid() and all(r.glyphIndexes()) for r in runs)
                if cocoa:
                    # 同一段中文汉字应使用一个真实字族；允许标点由合适的原生字体绘制。
                    # 统一的字族和已知字形才是验收条件，不猜测 CoreText 的私有文件名称。
                    han = {i for i, char in enumerate(text) if "\u4e00" <= char <= "\u9fff"}
                    shaped = {i: r.rawFont().familyName() for r in runs for i in r.stringIndexes() if i in han}
                    assert shaped.keys() == han and len(set(shaped.values())) == 1, (locale, text, shaped)
                else:
                    expected = QRawFont.fromFont(label.font()).familyName().casefold()
                    assert {r.rawFont().familyName().casefold() for r in runs} == {expected}
                assert sum(len(r.glyphIndexes()) for r in runs) == len(text)
        # 显式选回同一族也有独立语义：不能误走相同配置的返回分支，吞掉用户选择。
        explicit = family or "Serif"
        set_theme(preset, font=explicit, titlebar=False)
        assert host.font().families() == [explicit]
        assert host.font().styleStrategy() == baseline.styleStrategy()
    set_theme("native")
    assert host.font() == baseline


@pytest.mark.parametrize("locale", ["en_US", "ja_JP", "ko_KR", "zh_TW", "zh_HK"])
def test_other_locales_use_unchanged_host_font(host, locale):
    QLocale.setDefault(QLocale(locale))
    baseline = QFont(host.font())
    set_theme("premium")
    assert host.font() == baseline


def test_explicit_font_host_stack_and_missing_family_are_respected(host, monkeypatch):
    QLocale.setDefault(QLocale("zh_CN"))
    baseline = QFont(host.font())
    # 显式族并不要求预先安装；匹配、缺字回退仍是 Qt 的职责。
    set_theme("modern", font="Serif")
    assert host.font().families() == ["Serif"]
    set_theme("native")
    assert host.font() == baseline

    custom = QFont(baseline)
    custom.setFamilies(["Monospace", "Serif"])
    custom.setPixelSize(19)
    custom.setStyleStrategy(QFont.StyleStrategy.NoFontMerging)
    host.setFont(custom)
    set_theme("modern")
    assert host.font() == custom
    set_theme("native")
    assert host.font() == custom

    host.setFont(baseline)
    monkeypatch.setattr(theme_manager, "installed_simplified_sans", lambda: None)
    set_theme("studio")
    assert host.font() == baseline
    set_theme("native")
    assert host.font() == baseline


def test_cocoa_font_policy_does_not_force_a_replacement(host, monkeypatch):
    """仅验分支决策；Cocoa 的真实字形仍需在该平台测试。"""
    QLocale.setDefault(QLocale("zh_CN"))
    baseline = QFont(host.font())
    monkeypatch.setattr(QApplication, "platformName", lambda: "cocoa")

    def unexpected_lookup():
        pytest.fail("Cocoa 系统 UI 不应被已装候选族替换")

    monkeypatch.setattr(theme_manager, "installed_simplified_sans", unexpected_lookup)
    assert theme_manager.default_ui_font(baseline) == baseline
