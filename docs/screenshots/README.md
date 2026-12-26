# 真实 Qt 控件截图

七张图使用同一个 Gallery、相同的合成工程数据，运行真实 Python 3.12.16 / PySide6 6.12.1。Linux Qt offscreen，1280×820 逻辑与物理像素，DPR=1。它们是客户端绘制结果，不包括桌面合成器、系统阴影、Windows Snap 菜单或硬件 GPU 验收。没有浏览器模拟、AI 生成图或第三方商业素材。

| 主题 | 浅色 | 深色 |
|---|---|---|
| 原生对照 | [原图](gallery-native-light.png) | 未单列 |
| Modern | [原图](gallery-modern-light.png) | [原图](gallery-modern-dark.png) |
| Premium | [原图](gallery-premium-light.png) | [原图](gallery-premium-dark.png) |
| Studio | [原图](gallery-studio-light.png) | [原图](gallery-studio-dark.png) |

在仓库根目录复现：

```bash
uv run python -m sindreqtstyle.widgets.gallery --preset premium --mode dark --size 1280x820 --capture premium-dark.png
```

[工作台完整说明](../../examples/README.md) · [发布验收边界](../acceptance/)

第二轮同一离屏 Qt 6.12.1 环境、DPR=1、1280×820 实拍：[Modern 深色输入状态](gallery-input-states.png) · [Premium 深色扩展组件（Spring 档，可实际切换开关）](gallery-extras-premium-dark.png)。静态截图仅说明实际 Qt 控件与布局，回弹和减少动效另由 Qt 交互测试验证。

子页布局验收：当前两幅状态图已随紧凑分组布局重新实拍；1920×1080 与窄至 810×820 的实际 Qt 客户区使用相同布局，宽屏双列、窄屏顺序排列，控件行高及宽度由几何回归核对。独立编辑器亦验证实际 900/540 宽度两种布局，不以窗口请求尺寸冒充物理显示。
