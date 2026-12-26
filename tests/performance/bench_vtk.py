"""可选 VTK 测量。真实、同尺寸的 Qt 嵌入视窗，避免离屏渲染伪装物理验收。"""

import statistics
import re
import time

from PySide6 import QtWidgets


def device_evidence(report):
    """只评估本次实际驱动报告和数值，绝不把单个软件/未知环境当发布 GPU 矩阵。"""
    measured = report.get("status") == "measured"
    numeric = measured and report.get("loss_pct", float("inf")) <= 3
    identified = None
    if measured and report.get("device_class") == "verify_gpu_from_driver":
        renderer = next((line.casefold() for line in report.get("driver", [])
                         if line.strip().casefold().startswith("opengl renderer")), "")
        match = re.search(r"nvidia (?:geforce )?rtx (3060|4090)(?=$|[/,])", renderer)
        if match:
            # 不把同名笔记本 GPU、Ti 变体、软件 GL 或未知驱动算成这两种显卡。
            identified = "RTX " + match.group(1)
    return {"scene_numeric_target_met": numeric,
            "driver_reported_target_model": identified,
            "reported_model_numeric_target_met": bool(identified and numeric),
            "physical_gpu_verified": False,
            "release_target_matrix_complete": False}


def measure_vtk(app, style, *, frames=60, warmup=8):
    if app.platformName() not in {"xcb", "wayland", "windows", "cocoa"}:
        return {"status": "not_measured", "reason": "QPA is not a desktop window system"}
    try:
        import vtkmodules.vtkInteractionStyle
        import vtkmodules.vtkRenderingOpenGL2
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        from vtkmodules.vtkFiltersSources import vtkSphereSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkRenderer
    except ImportError:
        return {"status": "not_measured", "reason": "optional VTK runtime unavailable"}
    window = QtWidgets.QMainWindow()
    widget = QVTKRenderWindowInteractor(window)
    # 固定渲染视窗本身尺寸，不以窗框尺寸推断像素、帧率。
    widget.setFixedSize(960, 640)
    window.setCentralWidget(widget)
    window.show()
    app.processEvents()
    rw = widget.GetRenderWindow()
    renderer = vtkRenderer()
    rw.AddRenderer(renderer)
    sphere = vtkSphereSource()
    sphere.SetThetaResolution(256)
    sphere.SetPhiResolution(256)
    mapper = vtkPolyDataMapper()
    mapper.SetInputConnection(sphere.GetOutputPort())
    actor = vtkActor()
    actor.SetMapper(mapper)
    renderer.AddActor(actor)
    renderer.ResetCamera()
    widget.Initialize()
    rw.Render()
    try:
        caps = rw.ReportCapabilities()
        gl = [s.strip() for s in caps.splitlines()
              if s.strip().lower().startswith(("opengl vendor", "opengl renderer", "opengl version"))][:3]
        if not gl or not rw.SupportsOpenGL():
            return {"status": "not_measured", "reason": "actual OpenGL capability/driver unavailable",
                    "vtk_backend": rw.GetClassName(), "driver": gl}
        software = any(s in " ".join(gl).lower() for s in ("llvmpipe", "swiftshader", "softpipe", "software rasterizer"))
        samples = []
        expected_size = tuple(rw.GetSize())
        camera = renderer.GetActiveCamera()
        start_pos, start_focal, start_up = camera.GetPosition(), camera.GetFocalPoint(), camera.GetViewUp()
        for theme in ("native", "studio", "studio", "native", "studio", "native"):
            style.set_theme(theme)
            app.processEvents()
            if tuple(rw.GetSize()) != expected_size:
                return {"status":"not_measured", "reason":"viewport pixels changed across theme switch"}
            camera.SetPosition(*start_pos)
            camera.SetFocalPoint(*start_focal)
            camera.SetViewUp(*start_up)
            for _ in range(warmup):
                rw.Render()
            rw.WaitForCompletion()
            t0 = time.perf_counter()
            for _ in range(frames):
                camera.Azimuth(1)
                rw.Render()
            rw.WaitForCompletion()
            elapsed = time.perf_counter()-t0
            samples.append({"theme": theme, "frames": frames, "seconds": elapsed, "fps": frames/elapsed})
        native = statistics.median(s["fps"] for s in samples if s["theme"]=="native")
        studio = statistics.median(s["fps"] for s in samples if s["theme"]=="studio")
        return {"status": "measured", "device_class": "software" if software else "verify_gpu_from_driver",
                "driver": gl, "viewport_pixels": list(expected_size), "vtk_backend": rw.GetClassName(),
                "samples":samples,"native_median_fps":native,"studio_median_fps":studio,
                "loss_pct": round(100*(native-studio)/native, 4),
                "note":"synchronized throughput of this scene only, not an interactive CAD certification"}
    finally:
        widget.Finalize()
        window.close()
        window.deleteLater()
        style.set_theme("native")
        app.processEvents()
