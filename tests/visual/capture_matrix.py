"""从已安装的 Gallery 入口截取原始 Qt PNG；输出报告不代表主观视觉验收通过。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from PySide6.QtGui import QImage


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
    metadata_cmd = (
        "import json, platform, PySide6; from PySide6 import QtCore,QtGui; "
        "a=QtGui.QGuiApplication([]); s=a.primaryScreen(); "
        "print(json.dumps({'qt': QtCore.qVersion(), 'pyside': PySide6.__version__, "
        "'os': platform.platform(), 'qpa': a.platformName(), 'screen_dpr': s.devicePixelRatio(), "
        "'logical_screen':[s.size().width(),s.size().height()]}))"
    )
    evidence = []
    for preset, mode, scale in cases:
        env = {**os.environ, "QT_SCALE_FACTOR": scale}
        name = f"{preset}-{mode}-{scale}x.png"
        target = directory / name
        # 不允许把上一次留下的旧图误作这次通过。
        if target.exists():
            raise FileExistsError(f"请为每次验收指定新输出目录：{target}")
        run = subprocess.run([sys.executable, "-c", metadata_cmd], env=env, check=True,
                             capture_output=True, text=True, timeout=30)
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
    main()
