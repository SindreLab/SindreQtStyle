# 第四轮视觉候选：原生窗与工作台分开看

**状态：候选实现，不是用户视觉验收，不是平台发布。** 基点 `5c50617a8fa3998c1761252846c84891434881f5`。没有更改公开 API、运行依赖、窗口管理或 VTK 绘制，也没有给宿主窗口统一添加阴影/模糊/持续刷新。

## 看什么

1. [同窗对比](../screenshots/r4-same-dialog.png)：上为基点，下为候选。完全相同的 `QDialog`、原生控件、数据、布局、字体环境和 960×650 尺寸。应用既不指定颜色、业务 QSS、代理绘制，也不为主题提供特殊 objectName。图像均来自 Qt 客户区，仅在窗外添加说明。
2. [Premium 1:1 原图](../screenshots/r4-native-premium-light.png)，[三套主题](../screenshots/r4-six-presets.png)。Modern：开放内容面、顶部分隔、边栏的强调线；Premium：连续导航底、圆角内嵌区域、按下收平的短键程；Studio：低干扰的工具轨、较窄的控件、紧凑清晰的参数格。密度、圆角、材质仍可分开设置，不用修改业务布局。
3. [工作台原图](../screenshots/r4-workbench.png)：全局主题选项位于侧栏底部，页面工具位于文档区；记录与检验单形成连续的阅读面。工件使用**原先同一份合成数据**，没有用新的插画改善评审印象。
4. [实际按钮的默认/悬停/按下](../screenshots/r4-buttons.png)：`QTest.mousePress` 时截取同一原生控件，外框不动，下缘收窄、文字随键面下移。静态帧不能证明动画帧率。

## 可复现

Python 3.12.16 / PySide6 与 Qt 6.12.1，Linux offscreen，中文字体可用。普通窗由应用的 Qt 布局决定；三种主题不会偷偷重排宿主已有控件。复现前使用独立环境，以 wheel（非源码目录）运行：

```bash
uv sync --locked
uv build --wheel
uv pip install --reinstall --no-deps dist/sindreqtstyle-*.whl
QT_QPA_PLATFORM=offscreen python tests/visual/capture_native_settings.py premium-light /tmp/r4-settings
QT_QPA_PLATFORM=offscreen python -m sindreqtstyle.widgets.gallery --preset premium --mode light --size 1280x820 --capture /tmp/r4-gallery.png
QT_QPA_PLATFORM=offscreen python tests/visual/capture_material_detail.py /tmp/r4-buttons.png
```

`capture_native_settings.py` 同样接受 `modern-light/dark`、`premium-light/dark` 和 `studio-light/dark`。对照基点时，从当前版本传入同一个采集脚本，在两个不同的已安装 wheel 环境中分别运行。更改 `QT_SCALE_FACTOR` 可检查物理像素与逻辑像素。

## 实测边界

见[随附数据](visual-round4.json)：每张原图的 SHA-256、轮次与实际 wheel 哈希、Linux 回归、100/150/200% 缩放和同机性能用同一口径记录。截图不含系统桌面合成器，不证明 macOS、Windows 原机、硬件 VTK、Snap 或 Mica 通过。未评主观分数；终审必须由使用者看实际结果。

在这里安装的候选 wheel 基于 `a0d8e2ef2872`：151 项通过、6 项平台或可选依赖跳过；100/150/200% 倍率的定向原生控件和文字测试各 34 项通过。同机 1000 次实际换主题 + 1000 次创建/销毁窗口，未销毁瞬时窗 0；首次主题和绘制 72.0 ms、热切换 P95 44.0 ms、首次额外 RSS 12.0 MB、空闲 CPU 中位差 -0.118 个百分点。以上不等同整机长期无泄漏。

额外用 QtTest 真正按下普通原生主按钮并测文字像素范围：Premium 浅/深均下沉 2 个逻辑像素（138×32 外框不动），Modern 与 Studio 各下沉 1 像素。未用着色面积冒充位移。

## 独立视觉意见之后的精修

初版的蓝色导航和主操作竞争，表单标题与字段层次太近，所有字段统一过长。采纳独立意见，原生主题本身仅调整这些可复用的控件外观：低饱和选中底保留 2–3 逻辑像素定位色线、增强分组标题字重、普通键帽缩成一像素底缘，略减上下明暗反差。主操作仍使用品牌色，Premium 真实短键程保留 2 像素。用户自定义字体、材质及业务布局的控制权不变。

- [原业务窗在第四轮初版 / 精修中的实拍](../screenshots/r4-refined-same-dialog.png)：程序、窗口、内容及布局均不变，不能把改变宿主页面当主题引擎改进。
- [独立偏好设置示例（同一个新布局分别跑第三轮旧版、精修版）](../screenshots/r4-refined-preferences-comparison.png)：原生 QDialog、QListWidget、QComboBox、QCheckBox 等；可选的现有 panel 语义，不额外写 QSS。布局示例让文字说明与字段各有合理宽度，保留导航及原生交互。该示例的业务布局改进不是所有应用一行换主题就能获得。
- [偏好设置浅色原图](../screenshots/r4-refined-preferences-light.png) · [深色原图](../screenshots/r4-refined-preferences-dark.png) · [精修的完整三预设](../screenshots/r4-refined-six-presets.png) · [真实面板三态按钮](../screenshots/r4-refined-buttons.png) · [精修工作台](../screenshots/r4-refined-workbench.png)。

运行独立示例：

```bash
uv run python examples/preferences_app.py --preset premium --mode light
```

示例中应用色彩、密度、动效和标题栏实际生效；其余参数只保存在此演示会话中，不声称实现了文件缓存、翻译、缩放或项目恢复。恢复默认返回示例起始配置。新样例不是操作系统截图。仍需真实视觉确认和相应物理平台验收。

[精修实测数据、wheel 和图片哈希](visual-round4-refined.json)：安装 wheel 152 通过 / 6 跳过；100/150/200% 原生定向测试各 34 项通过。千次切换、千次建销实际完成；未销毁瞬时窗 0；首次 95.4 ms、热切换 P95 53.3 ms、RSS 增量 12.0 MB、空闲 CPU 中位差 -0.167 pp。仅此测试机、真实 Qt 客户区；不推广到合成器和硬件 VTK。

### 最后一处原生滑块轮廓

验收复查发现 Premium 浅色滑块的白芯轮廓在托盘底色为 2.89:1，在常见最深浅色侧栏底面只有 2.64:1。虽然轨道及白芯实拍仍可辨识，最终仅把边缘从 #8C8F98 派生至 #7F8189，最差底面 3.18:1；不改变滑块尺寸、白芯、蓝轨或任一宿主布局。[最终原窗](../screenshots/r4-final-native-light.png) · [同尺寸采样的两倍像素放大对照](../screenshots/r4-slider-outline.png)。图上数字是实际使用色值对常见底面的最小对比，不是每个抗锯齿边缘像素的测光值。

最终轮廓修正 wheel 全量 153 通过、6 跳过；100/150/200% 各 34/34。见[最终局部修正证据](visual-round4-slider.json)。上一段千次性能数字对应已经验过的精修候选，此最后一次只改浅色滑块派生的边缘色，不冒认前次计时为新 wheel 实测。

## 跨 QPA 的竖排进度文字修补

集中旧提交 `16fda181` 的 [X11](https://github.com/SindreLab/SindreQtStyle/actions/runs/52041377659/job/160910675161) 与 [Wayland](https://github.com/SindreLab/SindreQtStyle/actions/runs/52041377659/job/160910674867) 同时测得 Premium 深色竖排进度字芯反差 4.437:1，低于未修改的 4.5:1 验收线。固定 50% 进度、逆向填充、相同原生控件。原本纯色值为 4.706:1，不足以覆盖不同平台字形栅格化的差异。

只给低于 5.25:1 的派生正常进度填充补足余量，不改品牌色、按钮、窗口、布局或其它五套内置预设。用原 26×240 逻辑像素的同控件，在两个独立安装 wheel 的 Qt offscreen 环境复测：[之前原图](../screenshots/r4-vertical-progress-before.png) · [修后原图](../screenshots/r4-vertical-progress-after.png)，修后字芯 5.778:1、填充到轨道 4.251:1。完整回归 159 通过、6 跳过；真实 X11 与 Wayland 需检查新提交 CI。更早的原图对应当时所列基点，未事后替换作新提交证据。[机器可读记录](visual-round4-progress.json)。
