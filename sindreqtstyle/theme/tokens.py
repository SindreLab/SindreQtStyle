"""主题描述验证和设计参数解析。所有尺寸单位都是 Qt 逻辑像素。"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QColor

ROOT = Path(__file__).resolve().parents[1]
OPTIONS = {
    "mode": ("system", "light", "dark"),
    "density": ("compact", "normal", "comfortable"),
    "radius": ("sharp", "rounded", "soft"),
    "material": ("flat", "solid", "elevated", "glass"),
    "animation": ("none", "subtle", "spring", "mechanical"),
    "shadow": ("none", "light", "enhanced"),
    "backdrop": ("none", "mica", "acrylic"),
}
DEFAULTS = dict(density="normal", radius="rounded", material="flat", animation="subtle", shadow="light")
ROLES = frozenset("window surface surface_alt text muted border accent accent_text hover pressed selected selected_text disabled disabled_text focus".split())
OPTIONAL_ROLES = {"field", "button"}
DIMENSIONS = dict(
    compact=dict(height=26, titlebar_height=32, icon_size=16, spacing=4, duration_ms=100),
    normal=dict(height=32, titlebar_height=38, icon_size=18, spacing=8, duration_ms=150),
    comfortable=dict(height=40, titlebar_height=44, icon_size=20, spacing=12, duration_ms=200),
)
CUSTOM = {}


def choice(key, value):
    """校验配置项；未知枚举不应被悄悄忽略。"""
    if not isinstance(value, str) or value not in OPTIONS[key]:
        raise ValueError(f"{key} must be one of {', '.join(OPTIONS[key])}; got {value!r}")
    return value


def color(value):
    """只接受不透明 CSS 十六进制颜色，禁止将任意字符串插入 QSS。"""
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"expected #RRGGBB, got {value!r}")
    return value.upper()


def validate(name, config):
    """校验并复制自定义主题。调用方后续修改原字典不影响注册结果。"""
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", name) or name == "native":
        raise ValueError("invalid or reserved theme name")
    if not isinstance(config, Mapping):
        raise TypeError("theme configuration must be a mapping")
    cfg = deepcopy(dict(config))
    if set(cfg) - {"name", "defaults", "light", "dark", "metrics"}:
        raise ValueError("unknown preset fields")
    if cfg.get("name", name) != name:
        raise ValueError("preset name does not match registration name")
    defaults = cfg.get("defaults", {})
    if not isinstance(defaults, Mapping) or set(defaults) - DEFAULTS.keys():
        raise ValueError("invalid preset defaults")
    for k, v in defaults.items():
        choice(k, v)
    for mode in ("light", "dark"):
        roles = cfg.get(mode)
        if not isinstance(roles, Mapping) or not ROLES <= roles.keys() or set(roles) - (ROLES | OPTIONAL_ROLES):
            raise ValueError(f"{mode} must contain the design color roles; see the built-in presets")
        cfg[mode] = {k: color(v) for k, v in roles.items()}
    metrics = cfg.get("metrics", {})
    if not isinstance(metrics, Mapping) or set(metrics) - DIMENSIONS.keys():
        raise ValueError("unknown preset density")
    for density, spec in metrics.items():
        if not isinstance(spec, Mapping) or set(spec) - DIMENSIONS[density].keys():
            raise ValueError(f"invalid metrics for {density}")
        if any(type(v) is not int or not 0 <= v <= 500 for v in spec.values()):
            raise ValueError("metrics must be integers in [0, 500]")
    return cfg


@lru_cache(maxsize=1)
def builtins():
    """读取 wheel 内随包发布的三个独立视觉预设。"""
    return {p.stem: validate(p.stem, json.loads(p.read_text("utf-8")))
            for p in sorted((ROOT / "theme" / "presets").glob("*.json"))}


def presets():
    """获取预设注册表，不暴露底层字典。"""
    return {**builtins(), **CUSTOM}


def blend(first, second, share):
    a, b = QColor(first), QColor(second)
    rgb = [round(x * (1 - share) + y * share) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])]
    return QColor(*rgb).name().upper()


def luminance(value):
    rgb = QColor(value).getRgbF()[:3]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    return sum(v * w for v, w in zip(linear, (.2126, .7152, .0722)))


def contrast(first, second):
    """以 sRGB 相对亮度计算两个不透明颜色的对比度。"""
    dark, light = sorted((luminance(first), luminance(second)))
    return (light + .05) / (dark + .05)


def toward_readable(start, end, backgrounds, ratio):
    """沿一条色阶线找到第一个达标的 8 位颜色，已达标时完全保留原色。"""
    def visible(candidate):
        return all(contrast(candidate, background) >= ratio for background in backgrounds)

    if visible(start):
        return start
    if not visible(end):
        return end
    low, high = 0., 1.
    for _ in range(9):
        middle = (low + high) / 2
        if visible(blend(start, end, middle)):
            high = middle
        else:
            low = middle
    return blend(start, end, high)


def control_contrasts(t):
    """派生操作轮廓与进度用色，不改变品牌色、分隔线或业务控件的画法。

    Qt 的样式表默认不区分填充区和未填区的文字颜色。分别选择可读前景，
    只在品牌填充与轨道几乎同色时调节填充；不改变主题本身的品牌色。
    """
    surfaces = [t["window"], t["surface"], t["surface_alt"]]
    extremes = ("#000000", "#FFFFFF")
    edge_end = max(extremes, key=lambda ink: min(contrast(ink, bg) for bg in surfaces))
    t["indicator_outline"] = toward_readable(t["border"], edge_end, surfaces, 3.55)
    t["indicator_hover"] = toward_readable(t["muted"], edge_end, surfaces, 3.9)
    t["indicator_focus"] = toward_readable(t["focus"], edge_end, surfaces, 3.55)
    t["indicator_checked_edge"] = toward_readable(t["accent"], edge_end, surfaces, 3.55)

    track = t["surface_alt"]
    against = lambda background: max(extremes, key=lambda ink: contrast(ink, background))
    def readable(ink, background):
        return toward_readable(ink, against(background), [background], 4.65)

    fill = toward_readable(t["accent"], against(track), [track], 3.18)
    fill_ink = readable(t["accent_text"], fill)
    # Wayland 等后端的竖排文字栅格化使实际字芯对比低于纯色值。已有余量时
    # 保留原填充；不足时仅沿远离轨道的方向调节进度填充，使两种对比同时成立。
    # 这不修改业务读取的品牌色、按钮和选中态。
    if contrast(fill_ink, fill) < 5.25:
        fill_end, fill_ink_end = extremes if luminance(fill) < luminance(track) else extremes[::-1]
        fill = toward_readable(fill, fill_end, [fill_ink_end], 5.75)
        fill_ink = toward_readable(t["accent_text"], fill_ink_end, [fill], 5.75)
    inactive = toward_readable(t["disabled_text"], against(track), [track], 3.18)
    # 禁用文字在 Wayland 的旋转字体栅格化后也会低于色值对比。只沿远离轨道的
    # 方向微调灰填充，并给字芯保留 5.75:1 的色值余量。
    inactive_end, ink_end = extremes if luminance(inactive) < luminance(track) else extremes[::-1]
    inactive = toward_readable(inactive, inactive_end, [ink_end], 5.75)
    inactive_ink = toward_readable(t["text"], ink_end, [inactive], 5.75)
    t.update(progress_track=track, progress_ink=readable(t["text"], track), progress_fill=fill,
             progress_fill_ink=fill_ink, progress_disabled_fill=inactive,
             progress_disabled_ink=inactive_ink)


def ink_dir(ink):
    shade = "light-ink" if luminance(ink) > .4 else "dark-ink"
    return (ROOT / "icons" / shade).as_posix()


def gradient(a, b):
    return f"qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {a},stop:1 {b})"


def resolve(name, *, system_mode, system_font, **options):
    """生成一份便于用户阅读的配置和一份仅供引擎使用的平坦参数字典。"""
    try:
        preset = presets()[name]
    except (KeyError, TypeError):
        raise ValueError(f"unknown theme {name!r}; available: {', '.join(presets())}") from None
    cfg = {"theme": name, **DEFAULTS, **preset.get("defaults", {}), "mode": "system",
           "accent": None, "font": None, "titlebar": True, "backdrop": "none"}
    unknown = set(options) - (set(cfg) - {"theme"})
    if unknown:
        raise TypeError(f"unknown options: {sorted(unknown)}")
    cfg.update({k: v for k, v in options.items() if v is not None})
    for k in OPTIONS:
        choice(k, cfg[k])
    if type(cfg["titlebar"]) is not bool:
        raise TypeError("titlebar must be True or False")
    font = system_font if cfg["font"] is None else cfg["font"]
    if not isinstance(font, str) or not font.strip() or any(ord(x) < 32 or x in "'\";{}\\$" for x in font):
        raise ValueError("font must be a plain font-family name")
    mode = system_mode if cfg["mode"] == "system" else cfg["mode"]
    colors = dict(preset[mode])
    if cfg["accent"] is not None:
        accent = color(cfg["accent"])
        colors.update(accent=accent, focus=accent, selected=blend(colors["surface"], accent, .25),
                      selected_text=colors["text"],
                      accent_text="#000000" if luminance(accent) > .179 else "#FFFFFF")
    cfg.update(accent=colors["accent"], font=font, resolved_mode=mode)
    t = {**cfg, **colors}
    t.setdefault("field", t["surface"])
    t.setdefault("button", t["surface_alt"])
    density = cfg["density"]
    t.update(DIMENSIONS[density], **preset.get("metrics", {}).get(density, {}))
    radius = {"compact": 4, "normal": 6, "comfortable": 8}[density]
    t["radius"] = {"sharp": 2, "rounded": radius, "soft": radius + 3}[cfg["radius"]]
    t.update(font_family=font, icon_dir=ink_dir(t["text"]), on_accent_icon_dir=ink_dir(t["accent_text"]),
             field_height=max(t["height"] - 2, 18), button_height=max(t["height"] - 4, 16),
             button_top=1, button_bottom=1)
    t["duration_ms"] = 0 if t["animation"] == "none" else t["duration_ms"]
    lift = {"none": .015, "light": .045, "enhanced": .085}[cfg["shadow"]]
    for role, key in (("button", "button_fill"), ("hover", "button_hover"), ("pressed", "button_pressed")):
        base = t[role]
        if cfg["material"] in ("elevated", "glass"):
            depth = lift * (1.35 if cfg["material"] == "glass" else 1)
            top, bottom = blend(base, "#FFFFFF", depth), blend(base, "#000000", depth * .65)
            t[key] = gradient(bottom, top) if role == "pressed" else gradient(top, bottom)
        else:
            t[key] = blend(base, t["window"], .22) if cfg["material"] == "solid" else base
    control_contrasts(t)
    # 交互色向对比更高的一端变化；不能让正常态清晰而按下时文字消失。
    ink_luma = luminance(t["accent_text"])
    for key, share in (("accent_hover", .06), ("accent_pressed", .11)):
        toward = "#000000" if key == "accent_pressed" else t["accent_text"]
        candidate = blend(t["accent"], toward, share)
        luma = luminance(candidate)
        if (max(luma, ink_luma) + .05) / (min(luma, ink_luma) + .05) < 4.5:
            away = "#FFFFFF" if luminance(t["accent"]) > ink_luma else "#000000"
            candidate = blend(t["accent"], away, share)
        t[key] = candidate
    # 细分边缘与平面：材质有方向，不等于给整个窗口加投影。压下时光边收平。
    edge_depth = {"flat": .065, "solid": .08, "elevated": .17, "glass": .21}[cfg["material"]]
    t.update(control_edge=blend(t["border"], "#000000", edge_depth),
             hairline=blend(t["window"], t["border"], .68),
             panel_radius=min(t["radius"] + (4 if cfg["material"] in ("elevated", "glass") else 1), 14),
             chrome=blend(t["window"], t["surface"], .22),
             list_pad={"compact": 2, "normal": 3, "comfortable": 5}[density],
             row_body={"compact": 16, "normal": 20, "comfortable": 24}[density],
             item_inset={"compact": 3, "normal": 4, "comfortable": 5}[density],
             group_top_edge=blend(t["border"], t["surface"], edge_depth * 1.6))
    # 分组、列表和编辑表面不共用一个“卡片”处方。material 可独立覆盖；
    # 自定义预设即使另起名称，也可通过所选材质得到同样的语法。
    grouped = cfg["material"] in ("elevated", "glass")
    instrument = cfg["material"] == "solid"
    light_mode = mode == "light"
    t.update(
        rail_surface=(blend(t["surface_alt"], t["border"], .25) if grouped
                      else blend(t["window"], t["border"], .19 if instrument else .15)),
        panel_surface=(blend(t["window"], t["surface_alt" if light_mode else "surface"], .84)
                       if grouped else t["window"] if not instrument else t["surface_alt"]),
        panel_stroke=(blend(t["window"], t["border"], .23) if grouped else t["hairline"]),
        # Modern 用细顶线分节，Premium 用连续的托盘，Studio 用结构线绑定仪表组。
        panel_sides=int(grouped), panel_top=1, panel_bottom=int(grouped or instrument),
        panel_curve=t["panel_radius"] if grouped else 0,
        section_pad=max(3, t["spacing"] + (4 if grouped else 0)),
        section_title_gap="1.65em" if grouped else "1.55em",
        section_title_inset=0 if not grouped else t["spacing"],
        field_line=blend(t["field"], t["border"], .57 if grouped else .86),
        field_lower=blend(t["field"], t["muted"], .37 if instrument else .30),
        control_upper=blend(t["border"], t["surface"], .52 if grouped else .26),
        control_lower=blend(t["border"], t["text"], .10 if grouped else .12),
        select_marker=3 if not grouped else 2,
        thumb_core=(t["surface"] if not grouped or light_mode else "#E0E4EF"),
        thumb_rim=blend(t["muted"], t["surface"], .27) if grouped else t["accent"],
        thumb_diameter=(13 if grouped else 8 if instrument else 10),
        thumb_radius=(7 if grouped else min(t["radius"], 2 if instrument else 6)),
        thumb_overhang=(-6 if grouped else -4),
        # 平面与仪表按钮也可以有光边，但只有悬浮材质出现明确的下缘和键程。
        key_depth=1,
        face_hover_edge=blend(t["muted"], t["surface"], .39),
        primary_sole=blend(t["accent"], "#000000", .27 if grouped else .12),
    )
    # 标题栏、工具带和侧栏归属于同一窗口层，不给画布/业务 QWidget 重设背景。
    # 一像素克制的实体底缘；通过不改变总内边距的键程实现触感。
    if grouped and cfg["shadow"] != "none":
        t.update(button_top=0, button_bottom=2)
    t["press_offset"] = t["button_top"] + t["button_bottom"]
    # 小面积强调线而不是大型实心选中块。对深浅底和可自定义品牌色单独保证对比。
    selected_surfaces = [t["selected"], t["rail_surface"], t["surface"]]
    edge_end = max(("#000000", "#FFFFFF"), key=lambda ink: min(contrast(ink, bg) for bg in selected_surfaces))
    t["select_edge"] = toward_readable(t["accent"], edge_end, selected_surfaces, 3.2)
    # 深色选中行的背景比普通行更亮。空框须同时与行底及其自身填充可辨，
    # 只增强此状态；浅色、普通行以及禁用/已勾选状态不改变。
    t["selected_indicator_outline"] = (t["indicator_outline"] if light_mode else
        toward_readable(t["indicator_outline"], edge_end, selected_surfaces, 3.55))
    if grouped and light_mode:
        # 浅色白芯在相邻托盘或侧栏底面上也必须看清；只加深短轮廓，不改变槽/强调色。
        thumb_surfaces = [t["window"], t["surface"], t["surface_alt"], t["rail_surface"],
                          t["panel_surface"], t["thumb_core"]]
        thumb_end = max(("#000000", "#FFFFFF"),
                        key=lambda ink: min(contrast(ink, bg) for bg in thumb_surfaces))
        t["thumb_rim"] = toward_readable(t["thumb_rim"], thumb_end, thumb_surfaces, 3.15)
    t["chrome"] = t["rail_surface"]
    for key, base in (("primary_face", t["accent"]), ("primary_hover", t["accent_hover"])):
        # 不把白字的蓝按钮顶部漂白；对比度不足的自定义配色不再进一步降低。
        away = "#000000" if luminance(t["accent_text"]) > luminance(base) else "#FFFFFF"
        edge = blend(base, away, edge_depth * .82)
        t[key] = gradient(edge, base) if away == "#FFFFFF" else gradient(base, edge)
    return cfg, t
