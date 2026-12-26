"""报告分类不涉及渲染；真实渲染由独立 Qt/VTK 探针记录，不能使用分类案例作硬件证据。"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


spec = spec_from_file_location("vtk_report_contract", Path(__file__).resolve().parents[1] / "performance/bench_vtk.py")
helper = module_from_spec(spec)
spec.loader.exec_module(helper)


def test_even_fast_software_never_meets_target_gpu_gate():
    report = helper.device_evidence({"status": "measured", "device_class": "software",
                                     "loss_pct": -4.1, "driver": ["OpenGL renderer string: llvmpipe"]})
    assert report["scene_numeric_target_met"] and not report["reported_model_numeric_target_met"]
    assert not report["physical_gpu_verified"] and not report["release_target_matrix_complete"]


def test_unidentified_or_variant_gpu_does_not_imply_supported_target():
    for renderer in ("Mesa GL", "NVIDIA GeForce RTX 3060 Ti/PCIe/SSE2", "NVIDIA GeForce RTX 4090 Laptop GPU"):
        report = helper.device_evidence({"status": "measured", "device_class": "verify_gpu_from_driver",
                                         "loss_pct": 2.0, "driver": ["OpenGL renderer string: " + renderer]})
        assert report["scene_numeric_target_met"] and report["driver_reported_target_model"] is None
        assert not report["reported_model_numeric_target_met"]


def test_one_reported_target_model_never_satisfies_release_matrix():
    for model in ("3060", "4090"):
        measurement = {"status": "measured", "device_class": "verify_gpu_from_driver",
                       "loss_pct": -0.4, "driver": ["OpenGL renderer string: NVIDIA GeForce RTX " + model + "/PCIe/SSE2"]}
        report = helper.device_evidence(measurement)
        assert report["driver_reported_target_model"] == "RTX " + model
        assert report["reported_model_numeric_target_met"]
        assert measurement["loss_pct"] == -0.4
        assert not report["physical_gpu_verified"] and not report["release_target_matrix_complete"]
        assert not helper.device_evidence({**measurement, "loss_pct": 3.01})["reported_model_numeric_target_met"]
