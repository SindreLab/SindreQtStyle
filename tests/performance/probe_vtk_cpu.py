"""在真实 Qt X11 + Mesa 软件图形栈，用同一 VTK 视窗对照两种主题。"""

import argparse
import json
import os
from pathlib import Path
import platform
import traceback

import PySide6
from PySide6.QtWidgets import QApplication


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    metadata = {"platform": platform.platform(), "python": platform.python_version(),
                "qt": PySide6.__version__, "vtk": "not imported",
                "qpa_requested": os.environ.get("QT_QPA_PLATFORM"),
                "head_sha": os.environ.get("QTSTYLE_HEAD_SHA"), "checkout_sha": os.environ.get("GITHUB_SHA"),
                "software_requested": os.environ.get("LIBGL_ALWAYS_SOFTWARE") == "1",
                "scope": "synthetic 256x256 sphere, six paired batches, shared CPU software desktop, no GPU or 3% release qualification"}
    try:
        from vtkmodules.vtkCommonCore import vtkVersion
        import sindreqtstyle
        from bench_vtk import device_evidence, measure_vtk

        app = QApplication([])
        metadata.update(qpa=app.platformName(), vtk=vtkVersion.GetVTKVersion())
        if app.platformName() != "xcb":
            raise RuntimeError("本项要求实际 X11 QPA")
        report = measure_vtk(app, sindreqtstyle, frames=30, warmup=4)
        if report.get("status") == "measured" and report.get("device_class") != "software":
            report = {**report, "status": "not_measured", "reason": "actual renderer did not identify verified software rendering"}
        report.update(device_evidence(report))
    except Exception as error:
        traceback.print_exc()
        report = {"status": "not_measured", "reason": f"{type(error).__name__}: {error}"}
    evidence = {**metadata, **report}
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False))


if __name__ == "__main__":
    main()
