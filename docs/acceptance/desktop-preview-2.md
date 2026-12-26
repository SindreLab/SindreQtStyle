# 桌面兼容增量：可复查的阶段证据

以下结果只属于提交 [64ca5949](https://github.com/SindreLab/SindreQtStyle/commit/64ca59493650996a3deb3ba74090ada1b4a9418e)，不是其他提交的成绩，也不是 V1 发布认证。对应的 [GitHub Actions](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257) 实际检出了 PR 与主线的合并树。此轮 5 项中有 2 项失败，不能算全绿；最终合并的回执请另看 [PR #2](https://github.com/SindreLab/SindreQtStyle/pull/2)。

## 用户实际入口与低成本复现

- [Linux X11 / xcb](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416152007) 从 wheel 源码路径之外运行：98 通过、4 项有平台/可选依赖前提而跳过；最低 PySide6 6.8.0 另有 6/6。真实执行 README 的 `uv sync --locked --python 3.12`，独立和嵌入的 Gallery 均实际显示并截到 1280×820；基本矩阵 10 张，另有 9 张 1920×1080 原生控件页面图。
- [Weston / Wayland](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416152349) 98 通过、4 跳过。这是实际的 Wayland compositor，不是物理显示器，也不等于有真实输入 seat。
- 独立在 Linux 离屏 Qt 6.12.1 / Python 3.12.16 校验了该头的 68 份构建/运行/测试输入与 Git blob，安装的 wheel 内 63 个库文件与源码字节一致。wheel SHA-256：`cc3d5c438d8e9dc2a4e909b4e95c0b98e9b9caa6aeb43cbee295a5efeff2e99d`。冷首次设置并绘制 **86.35 ms**；21 次热切 P95 **25.95 ms**；首次 RSS 增加 **11.29 MB**；空闲 CPU 差 **−0.106 个百分点**（噪声内）。1000 次真实切换及 1000 个窗口显示/销毁，零残留窗口，绝不据此保证跨平台零泄漏。

本轮四个平台的 40 张基础原图、9 张额外 X11 控件页面和 2 张 README 入口图，共 **51 张**。均从正式附件重新解包，核对 SHA-256、PNG 尺寸与中文的实际排版字形/墨迹。实际 checkout：`7e817f7e04052f70479fe656e218a048467267d0`。原始阶段证据摘要见 [JSON](desktop-preview-2-64ca5949.json)。这些是 Qt 客户区截图，不是对实体桌面机壳、系统阴影或操作系统任务栏的照片。

## VTK：这是软件 CPU，不是 RTX

同一 Qt 客户区 **960×640**，VTK 9.3.1、`vtkXOpenGLRenderWindow`、OpenGL 4.5 / Mesa 25.2.8 / llvmpipe LLVM 20.1.2。固定一份 256×256 合成球体，原生主题与 Studio 交替，各三批，每批 30 帧：

| 主题 | 三批实际 FPS | 中位 FPS |
|---|---|---:|
| Native | 19.442、19.533、19.568 | 19.533 |
| Studio | 18.831、19.560、19.452 | 19.452 |

这一场景损失 **0.4154%**，这里只测到 CPU 软件渲染，不能推断交互 CAD 性能或填写实体 RTX 3060/4090 的 ≤3% 门槛。原始 6 批时间及驱动信息在 [xcb 日志及附件](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416152007)。

## Windows 平台效果与保存的失败

- [Windows Server 2025 / 原生 DWM](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416151641)：系统 build 26100、会话 2、真实 HWND、DWM 合成开启。Mica 和桌面 Acrylic 分别请求、读回、恢复旧值 0；所有 get/set/verify/restore HRESULT 均为 0。未报告系统非客户区渲染，`visual_verified=false`。这些 API 结果不是阴影/材质可见性的目测。
- [Windows Server 2022](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416152013)：build 20348 根据版本正常降级，不宣称支持 Mica。此轮另有一项失败：设置系统阴影的专属 QMainWindow 虽已显示，原 QWidget 接口未取得其 HWND。
- [macOS / Cocoa](https://github.com/SindreLab/SindreQtStyle/actions/runs/51885983257/job/160416152092)：Qt 异步下拉弹出和关闭已通过；此轮仍有一项失败：Tab 从输入框没有跳到测试预期的 Switch。没有据此改变用户系统键盘偏好。

物理 Windows 10/11 的多屏混合 DPI、任务栏/Snap、RTX 3060/4090 真实 CAD、原生材质人眼可见性、实际业务宿主和人工视觉评分仍需单独验收。[目标桌面复现命令与验收清单](README.md)。
