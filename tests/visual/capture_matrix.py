"""从已安装的 Gallery 入口截取原始 Qt PNG；输出报告不代表主观视觉验收通过。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from PySide6.QtGui import QImage


def probe_font(preset, mode):
    """从实际 Gallery 的标题控件读取字体；拒绝将缺字方框记录为可验收的视觉证据。"""
    import PySide6
    from PySide6 import QtCore, QtGui, QtWidgets
    from sindreqtstyle import set_theme
    from sindreqtstyle.widgets.gallery import Gallery

    # 下方独立截图进程运行的同一 Gallery 是简中界面；公开记录其语言，不改用户 OS。
    QtCore.QLocale.setDefault(QtCore.QLocale("zh_CN"))
    app = QtWidgets.QApplication([])
    baseline = QtGui.QFont(app.font())
    set_theme(preset, mode=mode)
    window = Gallery()
    window.resize(1280, 820)
    window.show()
    app.processEvents()
    sample = "定位法兰检验"
    label = next(label for label in window.findChildren(QtWidgets.QLabel) if label.text() == sample)
    label.ensurePolished()
    def shape(text):
        layout = QtGui.QTextLayout(text, label.font(), label)
        layout.beginLayout()
        line = layout.createLine()
        line.setLineWidth(2000)
        layout.endLayout()
        return layout.glyphRuns(0, len(text), QtGui.QTextLayout.GlyphRunRetrievalFlag.RetrieveAll)

    # 保留完整布局的 fallback 字体与实际字形。不用某个 run 的字符串索引猜测其他 run。
    full = [{"family": r.rawFont().familyName(), "glyphs": list(r.glyphIndexes()),
             "source_indexes": list(r.stringIndexes())} for r in shape(sample)]
    glyphs, missing = [], []
    for char in sample:
        valid = None
        for run in shape(char):
            font = run.rawFont()
            ids = list(run.glyphIndexes())
            if not font.isValid() or not ids or not all(ids):
                continue
            mapped = list(font.glyphIndexesForString(char))
            supports = font.supportsCharacter(ord(char))
            if supports or (mapped and all(mapped)):
                valid = {"character": char, "family": font.familyName(), "glyph": ids[0],
                         "supports_character": supports, "mapped_glyphs": mapped}
                break
        if valid:
            glyphs.append(valid)
        else:
            missing.append(char)
    def ink_digest(char):
        # 用控件的同一字体和逻辑 DPI 作真实绘制，裁掉四周空白，再比较墨迹。
        # 仅检查字形是否可辨，不将抗锯齿或不同系统的散列当作跨平台像素基准。
        image = QtGui.QImage(128, 128, QtGui.QImage.Format.Format_Grayscale8)
        image.setDotsPerMeterX(round(label.logicalDpiX() / 0.0254))
        image.setDotsPerMeterY(round(label.logicalDpiY() / 0.0254))
        image.fill(255)
        painter = QtGui.QPainter(image)
        painter.setFont(label.font())
        painter.setPen(QtCore.Qt.GlobalColor.black)
        painter.drawText(QtCore.QPointF(8, 95), char)
        painter.end()
        pixels = bytes(image.constBits())
        stride = image.bytesPerLine()
        ink = [divmod(i, stride) for i, gray in enumerate(pixels)
               if gray < 240 and i % stride < image.width()]
        if not ink:
            return None
        y, x = zip(*ink)
        lx, rx, ty, by = min(x), max(x) + 1, min(y), max(y) + 1
        mask = b"".join(pixels[i * stride + lx:i * stride + rx] for i in range(ty, by))
        return hashlib.sha256(f"{rx-lx}x{by-ty}:".encode() + mask).hexdigest()

    masks = {char: ink_digest(char) for char in sample}
    missing_mask = ink_digest("\u0378")  # 未分配的 Unicode 码点，作为本平台的缺字样本。
    ink_ok = None not in masks.values() and len(set(masks.values())) == len(sample) and missing_mask not in masks.values()
    all_glyphs = [g for r in full for g in r["glyphs"]]
    if missing or len(all_glyphs) < len(sample) or not all(all_glyphs) or not ink_ok:
        details = json.dumps({"text": sample, "missing": missing, "full_runs": full,
                              "glyphs": glyphs, "ink_sha256": masks, "missing_ink_sha256": missing_mask}, ensure_ascii=False)
        raise RuntimeError("实际 Qt 标题排版缺字或 .notdef 方框：" + details +
                           "。此截图不能作为视觉证据，请先为验收环境安装中文字体。")
    # 按整段的真实排版判断，而不是拼接逐字探针。允许 native 展示原平台的混排基线。
    # 缺少本机可选简中无衬线时明确标为未测，不将平台回退/字形齐全当作视觉通过。
    from sindreqtstyle.theme.manager import installed_simplified_sans
    available = installed_simplified_sans()
    faces = sorted({r["family"] for r in full})
    # QRawFont 报告物理字族（可能与本地化的请求名不同）；同样的字重/字号比较，
    # 杜绝整段都落到另一种衬线字体、却被错标为合格。
    requested = QtGui.QRawFont.fromFont(label.font()).familyName()
    if preset == "native":
        coherence = "native_baseline"
    elif app.platformName() == "cocoa":
        # Cocoa 独立 Gallery 使用系统 UI 字体，汉字实际回退到另一私有字体是正常现象。
        # 不把私有系统名当成宿主覆写，也不把它硬解释为 PingFang 的物理字体。
        if app.font() != baseline or len(faces) != 1:
            raise RuntimeError(f"Cocoa 未保留原生字体或标题仍混排：{faces}；排版：{full}")
        coherence = "one_native_cocoa_sc_ui_face"
    elif not available:
        coherence = "not_measured_no_local_sc_ui_face"
    elif available not in label.font().families():
        raise RuntimeError(f"独立 Gallery 的默认简中字族没有生效：{available}；请求：{label.font().families()}")
    elif len(faces) == 1 and faces[0].casefold() == requested.casefold():
        coherence = "one_shaped_sc_ui_face"
    else:
        raise RuntimeError(f"Qt 真实简中标题预期使用 {requested}，实际使用 {faces}；排版：{full}")
    screen = app.primaryScreen()
    return {"qt": QtCore.qVersion(), "pyside": PySide6.__version__, "os": platform.platform(),
            "qpa": app.platformName(), "screen_dpr": screen.devicePixelRatio(),
            "logical_screen": [screen.size().width(), screen.size().height()],
            "ui_locale": QtCore.QLocale().name(),
            "cjk_probe": {"text": sample, "requested_family": label.font().family(),
                          "requested_families": label.font().families(), "local_sc_ui_face": available,
                          "baseline_families": baseline.families(),
                          "resolved_primary_face": requested, "shaped_families": faces, "coherence": coherence,
                          "full_runs": full, "glyphs": glyphs, "ink_sha256": masks,
                          "missing_ink_sha256": missing_mask}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--size", default="1280x820", help="Qt 逻辑宽x高")
    parser.add_argument("--dpi-samples", action="store_true", help="新增 1.25/1.5/2 倍缩放排版检查")
    parser.add_argument("--feature-pages", action="store_true",
                        help="拍摄其它真实控件页，不用首页替代全量视觉证据")
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if args.feature_pages:
        # 不重复四端首页矩阵。只增加一组真实 X11 页面，覆盖不同控件和布局。
        cases = [("modern", "light", "1", 1, 0, "input-fields"),
                 ("premium", "dark", "1", 1, 1, "input-states"),
                 ("modern", "light", "1", 1, 2, "calendar"),
                 ("studio", "dark", "1", 2, 0, "data-table"),
                 ("studio", "light", "1", 2, 3, "data-tree"),
                 ("studio", "dark", "1", 3, 0, "window-mdiarea"),
                 ("premium", "light", "1", 4, 0, "components"),
                 ("modern", "dark", "1", 4, 1, "advanced-components"),
                 ("modern", "light", "1", 5, None, "theme-editor")]
    else:
        cases = [("native", "system", "1", 0, None, None)]
        cases += [(theme, mode, "1", 0, None, None)
                  for theme in ("modern", "premium", "studio") for mode in ("light", "dark")]
        if args.dpi_samples:
            cases += [("studio", "dark", scale, 0, None, None) for scale in ("1.25", "1.5", "2")]
    evidence = []
    for preset, mode, scale, page, tab, label in cases:
        env = {**os.environ, "QT_SCALE_FACTOR": scale}
        prefix = f"{label}-" if label else ""
        name = f"{prefix}{preset}-{mode}-{scale}x.png"
        target = directory / name
        # 不允许把上一次留下的旧图误作这次通过。
        if target.exists():
            raise FileExistsError(f"请为每次验收指定新输出目录：{target}")
        # 每种缩放在独立 Qt 进程内选择字体，不把家族名或已装字体数当作可读的证明。
        # 保留子进程 stderr：排版失败时，直接显示缺少的字符，而不是只输出非零返回码。
        run = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--probe-font", preset, mode],
                             env=env, check=True, stdout=subprocess.PIPE, text=True, timeout=30)
        info = json.loads(run.stdout)
        if os.environ.get("EXPECT_QPA") and info["qpa"] != os.environ["EXPECT_QPA"]:
            raise RuntimeError(f"实际 QPA 为 {info['qpa']}，与测试要求不同")
        command = [sys.executable, str(Path(__file__).resolve()), "--capture-zh-gallery",
                   "--preset", preset, "--mode", mode, "--size", args.size,
                   "--capture", str(target)]
        if page:
            command.extend(("--page", str(page)))
        if tab is not None:
            command.extend(("--tab", str(tab)))
        subprocess.run(command, env=env, check=True, timeout=60)
        image = QImage(str(target))
        if image.isNull() or min(image.width(), image.height()) < 20:
            raise RuntimeError(f"未得到真实 PNG：{name}")
        evidence.append({"file": name, "mode": mode, "theme": preset, "qt_scale_factor": scale,
                         "page": page, "tab": tab, "page_label": label or "inspection",
                         "requested_logical_size": args.size,
                         "actual_png_pixels": [image.width(), image.height()],
                         "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), **info})
    manifest = {"commit":os.environ.get("GITHUB_SHA"), "checkout_sha":os.environ.get("GITHUB_SHA"),
                "head_sha":os.environ.get("QTSTYLE_HEAD_SHA"), "images": evidence,
                "scope": "Qt client area, no compositor decoration; inspect actual desktop separately",
                "visual_approval": "pending independent human review"}
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    print(f"{len(evidence)} original Qt PNGs, manifest.json")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--probe-font":
        print(json.dumps(probe_font(sys.argv[2], sys.argv[3])))
    elif len(sys.argv) >= 2 and sys.argv[1] == "--capture-zh-gallery":
        from PySide6.QtCore import QLocale
        from sindreqtstyle.widgets.gallery import main as gallery_main

        QLocale.setDefault(QLocale("zh_CN"))
        raise SystemExit(gallery_main(sys.argv[2:]))
    else:
        main()
