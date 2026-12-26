# Linux Qt Widgets 研发快照 · 2026-12-26

本页是一个**开发候选**的可复核证据，不是 V1 正式发布证书。用真实 PySide6 程序在 Linux 的 offscreen 渲染后端运行，没有连接物理显示器。随后 PR 可能继续变化，最新平台结果以该 PR 最新提交的 Checks 为准。

**环境和入口。** Python 3.12.16，PySide6/Qt 6.12.1，x86_64。先从 sdist 重建纯 Python wheel，在独立消费者 venv 安装该 wheel，测试进程从源码树以外运行；PySide6、pytest、VTK 等测试依赖复用这台测试机的工具环境，不将其打入 wheel。运行文件指纹清单的 SHA-256 为 `ab53822eac7b9a4ccff90950ce22d450e6a240476184cba1971193b86915df40`；该快照 wheel SHA-256 为 `fcd9f37ea9435dbe2da6973cd8431db80c1425e2f7dd74815d66ede2df5e6ce1`，大小 72,142 B，仅声明 PySide6 一个必需运行依赖。构建时间不同，wheel 的二进制摘要可能不同；源码可按清单复核。

| 可复核项目 | 快照实测 | 不能据此推出 |
|---|---:|---|
| 已安装 wheel 测试 | 45 通过，1 项原生 Windows 命中测试跳过 | 不是 Windows/macOS 通过 |
| set_theme 首次设置、事件处理至重绘 | 80.8 ms | 不含 Python 与 Qt 进程启动；import 独立计时 |
| 可见普通窗口热切换 | P95 121.7 ms（21 次） | 托管机有并发负载，不是所有业务窗口的保证 |
| 首次设置后的进程 RSS 增量 | 11.06 MB | 不是产品的总内存 |
| 空闲 CPU 相对 Native | -0.06 个百分点（接近测量噪声） | 不代表主题能够降低 CPU |
| 真实主题切换 / 显示并销毁对话框 | 各 1000 次，无崩溃，已销毁检查无残留 | 不是全部平台无泄漏的证明 |
| 真实 Gallery PNG | 原生 1 张、三种主题 × 深浅两色、另 3 组 DPR | 不是操作系统原生装饰截图或人工美感评分 |

**DPI。** 固定 1280×820 逻辑像素窗口，DPR 1、1.25、1.5、2 分别导出 1280×820、1600×1025、1920×1230、2560×1640 的真 PNG。这里是 Qt 缩放变量驱动的离屏覆盖，不是移动窗口跨物理显示器。此前图纸孔径文字和引线误用了浅色选区色；独立复看修正后的 [Modern 浅色](../screenshots/gallery-modern-light.png) 与 [Premium 深色](../screenshots/gallery-premium-dark.png)，两者都能辨清孔径与剖面尺寸。

**热切换内存，经对照而不是猜测。** 首轮 1000 次中 RSS 有小幅持续上行，故另起两个干净进程对照：同场景分别用完整主题切换与原生 Qt 直接交替设置同样的 QSS、QPalette。各 3000 次，并采样实际存活控件和绑定包装对象。

| 组别 | 第100次 | 第1000次 | 第2000次 | 第2500次 | 第3000次 | 存活控件/绑定包装对象（初→末） |
|---|---:|---:|---:|---:|---:|---|
| 完整主题 | 80.22 MB | 85.75 MB | 91.23 MB | 91.56 MB | 91.63 MB | 52/533 → 52/533 |
| 原生 Qt 样式调用 | 75.31 MB | 83.61 MB | 89.10 MB | 89.41 MB | 89.45 MB | 38/476 → 38/476 |

两组后段均趋稳；不能据单条 RSS 曲线判真泄漏或跨平台「零泄漏」。UI 对象保持存活时，Linux/glibc 的一次性分配器回收仅作诊断，未在产品代码调用。详细间隔、原始 RSS、耗时和图片摘要请看 [JSON 记录](linux-qt6.12-offscreen.json)；复现脚本为 tests/performance/bench.py、tests/performance/diagnose_rss.py、tests/visual/capture_matrix.py。

**仍待验收。** Windows 10/11 实际桌面（Snap、多屏高 DPI/全屏）、macOS 实机、X11/Wayland 实际桌面与原生系统控件、RTX 3060/4090 上 VTK/OpenGL 的真实 FPS 差、长期内存与人工视觉验收仍需独立证据。离屏 PNG 不能替代以上项。未发布 PyPI 或 GitHub Release。
