# 使用与扩展

先创建 QApplication；从 GUI 线程调用。一个进程只需设置一次主题。已存在的窗口与新窗口共用主题，单窗口特例用 `set_titlebar(window, False)`。如无安全更换装饰的条件（例如带原生 GL 上下文），保留系统标题栏，不影响其余控件使用 QSS。

| API | 契约 |
| --- | --- |
| `set_theme("modern", **选项)` | 设置 global theme；取值见下方。原始 QApplication 的 QSS、palette 和 font 在首轮接管时保存，选择 native 后可重新接管新的应用基线。 |
| `get_theme()` | 返回副本；活动预设含 theme、mode、resolved_mode、density、radius、material、animation、accent、font、shadow、titlebar、backdrop。原生模式返回 theme=native，不虚构一套设计色。 |
| `get_themes()` | 当前注册的预设列表。native 是恢复指令而非第四套主题。 |
| `add_theme(name, config, *, replace=False)` | 注册独立预设；接收复制后的纯数据，不执行主题数据。默认不覆盖同名预设。 |
| `get_color("accent")` | 读取当前主题 #RRGGBB 语义色；不认识的名称或原生模式抛出 KeyError。 |
| `get_icon("search", color=None, size=None)` | 返回 QIcon；未指定色时跟随应用 palette；保留原生图标机制。 |
| `set_animation("none")` | 单独调整动作档位，不改其它选项。 |
| `get_titlebar(window)` | 返回实际已安装的 QWidget；未安装、被排除或平台降级返回 None。 |
| `show_gallery()` / `show_theme_editor()` | 有 QApplication 时显示并返回窗口；独立运行时创建应用并进入事件循环。 |

**独立覆盖**：`mode=system|dark|light`、`density=compact|normal|comfortable`、`radius=sharp|rounded|soft`、`material=flat|solid|elevated|glass`、`animation=none|subtle|mechanical|spring`、`accent="#RRGGBB"`、`font="字体家族名"`、`shadow=none|light|enhanced`、`titlebar=True|False`。系统背景材质另用 `backdrop=none|mica|acrylic` 显式请求，默认 none。返回的 `backdrop` 是用户请求，并不承诺合成器实际呈现；不支持时保留 Qt 样式。`material="glass"` 只修改本地控件材质，不会自动启用系统效果。光照、对比和边缘来自主题参数；不为材质或阴影向每个窗口加满屏模糊效果。系统跟随使用 Qt 的 colorSchemeChanged 通知；后端未声明色彩模式时采用首次启动时的窗口亮度。

## 自定义一套品牌方案

最小的自定义不需要建预设：`set_theme("modern", accent="#126B64")`。需要命名复用时，复制包内 JSON 并按角色调整：

```python
import json
from importlib.resources import files
from sindreqtstyle import add_theme, set_theme

data = json.loads(files("sindreqtstyle.theme").joinpath("presets/modern.json").read_text("utf-8"))
data["name"] = "atelier"
data["defaults"].update(density="compact", radius="soft")
data["light"].update(accent="#274E75", accent_text="#FFFFFF", focus="#274E75")
data["dark"].update(accent="#A8CBEB", accent_text="#0A2030", focus="#A8CBEB")
add_theme("atelier", data)
set_theme("atelier")
```

自定义 JSON 可以随调用方资源发布；不需要修改 SindreQtStyle 源码。若需要给普通业务按钮一个主要操作角色：在展示前对 QPushButton 设 `setProperty("sindreRole", "primary")`；标准对话框默认按钮也保留其语义。主题不会重建这些按钮或替换业务信号。
