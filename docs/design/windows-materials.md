# Windows DWM 原生系统效果

本模块与业务控件样式的 material 维度独立。QSS 的玻璃材质（glass）不会自动打开系统 Mica 或亚克力。普通默认主题不需要改变系统设置，也不会尝试用自绘阴影代替系统阴影。

## 能力边界

| 能力 | 条件与行为 | 怎样验收 |
| --- | --- | --- |
| 保留系统阴影 | 未确认扩展边框所有权的 HWND，不改变扩展边框或非客户区策略。 | 状态为 system-managed；没有承诺增加阴影。 |
| 可选系统边框扩展 | 专属的、已创建、兼容 HWND，且调用者能保证旧扩展 margin 为零、使用期间无其他写入者。通过公开 DwmExtendFrameIntoClientArea 申请 1 物理像素边框，最大化时还原。 | 原始 HRESULT 与 restore_frame；frame-extended 只表示延伸边框被接受，最终阴影显示须真实桌面复核。 |
| Mica | 显式请求 mica，原生 windows QPA，系统版本至少 Windows 11 build 22621，同时 DWM 合成和属性读写均支持。 | DWMWA_SYSTEMBACKDROP_TYPE 读旧值、设置 MAINWINDOW、再读取并比较，恢复时还原精确旧值。 |
| 桌面亚克力 | 同上，显式请求 acrylic，设置 TRANSIENTWINDOW。本效果由系统决定是否启用。 | 同上，读回匹配才报告 applied。 |
| Linux / macOS / 未有 HWND / 系统拒绝 | 无原生调用或明确降级，继续普通主题。 | 不开其他特效，不制造 HWND。 |

DwmExtendFrameIntoClientArea 没有公开的旧 margin getter；不采用只能设置而不能读取原状态的非客户区策略来强制阴影。不能证明所有权的现有业务窗口，保持系统原样。调用者在确认框架所有权后方可请求 frame_owned=True；普通标题栏默认 False。

新材质的系统属性在不透明的 Qt 客户区后面可能完全被遮住。此外，系统透明效果设置、电源策略、远程桌面等都会影响原生材质显示。实现不为了展示材质而切换业务窗口的 WA_TranslucentBackground、截屏再模糊、改窗口过程或向整窗添加图形特效。真正的桌面阴影、Mica、Acrylic 外观还要使用 Windows 11 实际可见窗口验证；CI 中 API 成功不应冒充视觉通过。

## 窗口适配器约定

每个由窗口管理器接管的 Decoration 持有一个 WindowEffects(window) 实例。仅在显示、句柄/状态变化和主题配置改变时调用 apply(shadow=..., backdrop=..., frame_owned=...)。默认不接管 margin。恢复原生窗口样式前先 effects.restore()；若晚到原生渲染表面则只恢复自己曾修改的效果，不重建窗口。窗口销毁或句柄变更后丢弃旧句柄状态，防止 HWND 重用后误写其他窗口。

返回字典包含 backend、shadow、backdrop、resolved_backdrop、reason、native_results 和 visual_verified。视觉是否达到目标由独立实拍决定，当前 API 的 visual_verified 始终 False。读取诊断时也不会创建原生窗口句柄。恢复时优先保留宿主在本库之后设置的 backdrop 值，不能读取原值则不开始修改。

## 验收

执行 python -m pytest tests/integration/test_platform_material.py。事务测试使用明确区分的 stub 验证不可读属性、旧值恢复、宿主接管、句柄变化、不支持系统和 HRESULT 失败。Windows 正式 runner 使用真实 windows QPA 及专属新 HWND 取得实际 HRESULT、属性读回及恢复，输出 DWM_REAL_HWND_RESULT。Windows Server 2022 build 20348 低于 Mica/Acrylic 所需的客户系统版本；只验系统边框及正确降级，不计原生材质生效。符合系统版本的 runner 仍需实际返回码，不能因 OS 版本满足便断言能力。仅 Linux 离屏时，真实 DWM 测试应跳过而不是伪造通过。

## 官方依据

- [DWM 窗口属性和平台支持范围](https://learn.microsoft.com/windows/win32/api/dwmapi/ne-dwmapi-dwmwindowattribute)
- [DWM_SYSTEMBACKDROP_TYPE](https://learn.microsoft.com/windows/win32/api/dwmapi/ne-dwmapi-dwm_systembackdrop_type)
- [DwmGetWindowAttribute](https://learn.microsoft.com/windows/win32/api/dwmapi/nf-dwmapi-dwmgetwindowattribute)
- [DwmSetWindowAttribute](https://learn.microsoft.com/windows/win32/api/dwmapi/nf-dwmapi-dwmsetwindowattribute)
- [DwmExtendFrameIntoClientArea](https://learn.microsoft.com/windows/win32/api/dwmapi/nf-dwmapi-dwmextendframeintoclientarea)
- [DWM 组合与自定义边框](https://learn.microsoft.com/windows/win32/dwm/customframe)

仅使用公开 API 的参数含义，未复制其他项目实现。
