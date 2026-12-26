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

    app = QtWidgets.QApplication([])
    set_theme(preset, mode=mode)
    window = Gallery()
    sample = "定位法兰检验"
    label = next(label for label in window.findChildren(QtWidgets.QLabel) if label.text() == sample)
    label.ensurePolished()
    layout = QtGui.QTextLayout(sample, label.font(), label)
    layout.beginLayout()
    line = layout.createLine()
    line.setLineWidth(2000)
    layout.endLayout()
    runs = layout.glyphRuns(0, len(sample), QtGui.QTextLayout.GlyphRunRetrievalFlag.RetrieveAll)
    glyphs = {}
    for run in runs:
        font = run.rawFont()
        for index, glyph in zip(run.stringIndexes(), run.glyphIndexes(), strict=True):
            if index < len(sample) and glyph and font.isValid() and font.supportsCharacter(ord(sample[index])):
                glyphs[index] = {"character": sample[index], "family": font.familyName(), "glyph": glyph}
    missing = [char for index, char in enumerate(sample) if index not in glyphs]
    if missing:
        raise RuntimeError("Qt 实际排版缺少中文字形：" + "".join(missing) +
                           "。请为验收环境安装中文字体，如 Noto Sans CJK；此截图不能作为视觉证据。")
    screen = app.primaryScreen()
    return {"qt": QtCore.qVersion(), "pyside": PySide6.__version__, "os": platform.platform(),
            "qpa": app.platformName(), "screen_dpr": screen.devicePixelRatio(),
            "logical_screen": [screen.size().width(), screen.size().height()],
            "cjk_probe": {"text": sample, "requested_family": label.font().family(),
                          "glyphs": [glyphs[index] for index in range(len(sample))]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--size", default="1280x820", help="Qt 逻辑宽x高")
    parser.add_argument("--dpi-samples", action="store_true", help="新增 1.25/1.5/2 倍缩放排版检查")
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    cases = [("native", "system", "1")]
    cases += [(theme, mode, "1") for theme in ("modern", "premium", "studio") for mode in ("light", "dark")]
    if args.dpi_samples:
        cases += [("studio", "dark", scale) for scale in ("1.25", "1.5", "2")]
    evidence = []
    for preset, mode, scale in cases:
        env = {**os.environ, "QT_SCALE_FACTOR": scale}
        name = f"{preset}-{mode}-{scale}x.png"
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
        subprocess.run([sys.executable, "-m", "sindreqtstyle.widgets.gallery",
                        "--preset", preset, "--mode", mode, "--size", args.size,
                        "--capture", str(target)], env=env, check=True, timeout=60)
        image = QImage(str(target))
        if image.isNull() or min(image.width(), image.height()) < 20:
            raise RuntimeError(f"未得到真实 PNG：{name}")
        evidence.append({"file": name, "mode": mode, "theme": preset, "qt_scale_factor": scale,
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
    else:
        main()
