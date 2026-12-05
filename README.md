# SpriteEdit 2.0

Diablo II Resurrected `.sprite` 精灵编辑器（Python + Tkinter，自绘 Windows 11 Fluent 风格界面）。

## 功能

- 读写 `.sprite`（v31 RGBA / v61 DXT5）与 `.lowend.sprite`；DXT5 解码使用 numpy 向量化（约为纯 Python 的 16 倍），并支持「另存为 DXT5…」内置 BC3 编码
- 帧条带浏览：缩略图按需懒加载、跳帧、拖拽排序、多选、复制粘贴（系统剪贴板，可跨实例）、插入/删除/导入帧
- 批量导入：一次选择多张图像，校验尺寸后按顺序追加为连续帧（需先打开文件；工具栏「批量导入」或 文件 → 批量导入图像…）
- 画布：10%–1000% 缩放（滑块 / 滚轮以画布中心为锚点 / `Ctrl +/-`）、实际大小、适应窗口、平移锁定
- 变换与滤镜：旋转、翻转、色相/饱和度调整
- 导出：主区域导出全部帧（帧条带 PNG），箭头菜单导出当前帧
- 双主题（暗夜琥珀 / 雾白浅色），切换后保留文档状态并持久化到 `%APPDATA%\SpriteEdit\settings.json`
- 12 种界面语言（简体中文 / 繁體中文 / English / 日本語 / 한국어 / Русский / Español / Português (Brasil) / Français / Deutsch / Polski / Türkçe）：首次启动按系统语言自动选择（不支持的系统语言回落简体中文），之后可在「语言」菜单切换并即时生效
- 目录侧栏、拖放打开、撤销栈（上限 30 步）、最近文件列表、大文件保存进度提示

## 运行

```powershell
python spriteedit\main.py
```

命令行转换：

```powershell
python spriteedit\main.py sprite2png <file.sprite>
python spriteedit\main.py img2sprite <file.png>
```

## 构建单文件 EXE

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SpriteEdit ^
  --icon spriteedit\icon.ico --add-data "spriteedit\icon.ico;." ^
  --distpath dist --workpath build --specpath build --optimize 1 ^
  --exclude-module tkinter.test --exclude-module test --exclude-module unittest ^
  --exclude-module doctest --exclude-module pydoc --exclude-module pydoc_data ^
  --exclude-module lib2to3 --exclude-module numpy.testing ^
  --exclude-module numpy.f2py --exclude-module numpy.distutils spriteedit\main.py
```

## 目录结构

```
spriteedit/                   源码（main.py / gui.py / d2rsprite.py / i18n.py / clipboard_image.py / icon.ico）
docs/UI设计说明.md             界面设计说明
docs/UI设计验收报告.md         验收报告与回归用例
docs/ui-acceptance-shots/     验收截图
docs/ui-mockups/              帧缩略图条设计稿
docs/设计提案/                 主题与字体方案稿
```

## 文档

- [UI 设计说明](docs/UI设计说明.md)
- [UI 设计验收报告](docs/UI设计验收报告.md)
- [验收截图](docs/ui-acceptance-shots)
- [缩略图条设计稿](docs/ui-mockups)

## 快捷键

| 快捷键 | 功能 |
| --- | --- |
| `Ctrl+O` / `Ctrl+N` / `Ctrl+S` / `Ctrl+Shift+S` / `Ctrl+W` | 打开 / 新建 / 保存 / 另存为 / 关闭 |
| `Ctrl+Z` / `Ctrl+U` | 撤销 |
| `Ctrl+C` / `Ctrl+V` | 复制帧 / 粘贴帧 |
| `Ctrl +/-` | 放大 / 缩小 |
| `Ctrl+1` | 实际大小 100% |
| `Ctrl+F` / `F` | 适应窗口 |
| `Ctrl+0` / `0` | 重置平移 |
| `Ctrl+T` | 切换主题 |
| `←` / `→` | 上一帧 / 下一帧 |
