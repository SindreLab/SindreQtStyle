"""托管 Cocoa 验收：原进程实时打印失败项，仅提取该进程原生故障线程符号。"""
import json
import sys
import time
from pathlib import Path


def crash_frames(raw, pid):
    """验证进程号并仅返回崩溃线程的二进制文件名和符号，不返回路径或地址。"""
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError:
        # macOS 的 .ips 通常是单行头信息加第二个独立的 JSON 对象。
        doc = json.loads(raw.partition("\n")[2])
    if not isinstance(doc, dict) or doc.get("pid") != pid:
        return []
    images = doc.get("usedImages") or []
    threads = doc.get("threads") or []
    fault = doc.get("faultingThread")
    thread = next((row for row in threads if row.get("triggered")), None)
    if thread is None and isinstance(fault, int) and 0 <= fault < len(threads):
        thread = threads[fault]
    frames = []
    for row in (thread or {}).get("frames", [])[:32]:
        i = row.get("imageIndex")
        image = images[i] if isinstance(i, int) and 0 <= i < len(images) else {}
        name = Path(image.get("name") or image.get("path") or "?").name
        symbol = row.get("symbol") or "<no symbol>"
        frames.append(f"{name}: {symbol[:180]}")
    return frames


def main(pid):
    """等待本次 Python 进程的系统诊断；无匹配时说明缺失，不推断原因。"""
    folder = Path.home() / "Library/Logs/DiagnosticReports"
    for _ in range(10):
        for report in sorted(folder.glob("[Pp]ython*.ips"), reverse=True)[:12]:
            try:
                frames = crash_frames(report.read_text(), pid)
            except (OSError, ValueError, TypeError):
                continue
            if frames:
                print("Native frames for this Cocoa test process:", *frames, sep="\n")
                return
        time.sleep(.5)
    print("No native crash frames available for this Cocoa test process.")


class FailureDetails:
    """原生进程若在测试末尾前崩溃，已经出现的 Python 失败也不会被吞掉。"""

    def pytest_runtest_logreport(self, report):
        if report.failed:
            print(f"FAIL {report.nodeid} ({report.when})", report.longreprtext, sep="\n", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--pytest":
        import pytest
        raise SystemExit(pytest.main(sys.argv[2:], plugins=[FailureDetails()]))
    main(int(sys.argv[1]))
