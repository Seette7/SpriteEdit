# SpriteEdit 2.0

Diablo II Resurrected `.sprite` 精灵编辑器（Python + Tkinter，自绘 Windows 11 Fluent 风格界面）。

## 功能

- 读写 `.sprite`（v31 RGBA / v61 DXT5）与 `.lowend.sprite`
- 帧条带浏览：缩略图跳帧、拖拽排序、多选、复制粘贴、插入/删除/导入帧
- 批量导入：一次选择多张图像，校验尺寸后按顺序追加为连续帧（需先打开文件；工具栏「批量导入」或 文件 → 批量导入图像…）
- 画布：10%–1000% 缩放（滑块 / 滚轮以画布中心为锚点 / `Ctrl +/-`）、实际大小、适应窗口、平移锁定
- 变换与滤镜：旋转、翻转、色相/饱和度调整
- 导出：主区域导出全部帧（帧条带 PNG），箭头菜单导出当前帧
- 双主题（暗夜琥珀 / 雾白浅色），切换后保留文档状态并持久化到 `%APPDATA%\SpriteEdit\settings.json`
- 多语言界面（简体中文 / English / 한국어），默认简体中文，可在「视图 → 语言」中切换并即时生效
- 目录侧栏、拖放打开、撤销栈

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
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SpriteEdit-2.0 ^
  --icon spriteedit\icon.ico --add-data "spriteedit\icon.ico;." ^
  --distpath dist --workpath build --specpath build spriteedit\main.py
```

## 目录结构

```
spriteedit/            源码（main.py / gui.py / d2rsprite.py / icon.ico）
UI设计说明.md           界面设计说明
UI设计验收报告.md       验收报告与回归用例
ui-acceptance-shots/   验收截图
ui-mockups/            帧缩略图条设计稿
设计提案/              主题与字体方案稿
```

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
