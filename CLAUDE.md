# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

Tilf 是一个基于 PySide6 的像素画编辑器，用于创建小型精灵图和图标。通过 PyInstaller 打包为单文件可执行程序，跨平台运行（Windows/macOS/Linux）。

## 常用命令

```bash
# 运行应用（开发模式）
python main.py

# 安装依赖
pip install pyside6 pyinstaller pillow

# 打包为可执行文件
pyinstaller --name tilf --onefile --windowed --icon assets/icon.icns --add-data assets:assets --add-data style.qss:. main.py

# macOS/Linux 一键构建
make
```

没有测试套件。

## 架构

```
main.py              # 入口：创建 QApplication、加载样式表、启动 TilfEditor
state.py             # AppState: 全局状态管理（脏标记、文件路径、颜色、工具），通过 Qt Signal 通知变更
file_manager.py       # FileManager: 文件操作（新建/打开/保存/导出/自动保存）
ui/
  editor.py           # TilfEditor(QMainWindow): 主窗口，组装 Canvas、Toolbar、StatusBar、Preview Dock
  canvas.py           # Canvas(QWidget): 像素网格绘制、缩放、网格显示、撤销/重做栈、工具调度
  toolbar.py          # Toolbar: 从 config.TOOLBAR_ACTIONS 和 config.TOOLS 构建工具栏和按键绑定
  dialogs/            # 对话框（新建画布、关于、多选）
tools/
  base_tool.py        # BaseTool(ABC): 工具基类，定义 mousePress/Move/Release + paint 接口
  shape.py            # Shape(BaseTool): 形状工具基类，预览/约束/绘制矩形区域
  rect.py             # Rect(Shape): 矩形工具
  ellipse.py          # Ellipse(Shape): 椭圆工具
  pencil.py           # Pencil: 像素绘制，Alt 键切换背景色
  eraser.py           # Eraser: 擦除（用背景色覆盖像素）
  fill.py             # Fill: 泛洪填充
  eyedropper.py       # Eyedropper: 拾取颜色
utils/
  config.py           # 所有常量、ToolType 枚举、TOOLS 字典、TOOLBAR_ACTIONS 列表
  resource_path.py    # 兼容 PyInstaller 的资源路径解析（sys._MEIPASS 回退）
```

## 关键设计

- **状态中心化**: `AppState` 是唯一的状态源，通过 Qt Signals 通知 UI 变更。所有组件持有 `AppState` 引用。
- **工具注册**: 新工具需在 `config.py` 的 `ToolType` 和 `TOOLS` 字典中注册，然后在 `canvas.py` 的 `_create_tools()` 中实例化。工具栏由 `config.TOOLBAR_ACTIONS` 驱动生成。
- **循环引用处理**: `canvas.py` 和 `tools/` 之间存在循环导入。`Canvas` 使用 `TYPE_CHECKING` 和延迟导入（在 `_create_tools()` 内部）解决。
- **撤销/重做**: 基于 `QImage.copy()` 的快照栈（上限 50，定义在 `HISTORY_LIMIT`）。
- **预览 Dock**: `AppState.image_changed` 信号触发 `_refresh_preview()` 更新实时预览。
- **形状工具**: `Shape` 基类使用预览层（`_preview_image`）在拖动时实时预览，释放时绘制到画布。Shift 键约束正方形/圆形。
