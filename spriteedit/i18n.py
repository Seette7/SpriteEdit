"""界面多语言：以中文为源语言，英/韩文按原文或文案模板匹配。

用法：
    import i18n
    i18n.set_language("en")
    label = i18n.t("保存")

动态文案用 {0} {1} 占位，调用方格式化：
    i18n.t("帧 {0} / {1}").format(current + 1, count)
"""

from __future__ import annotations

import re

LANGUAGES = {"zh": "简体中文", "en": "English", "ko": "한국어"}
DEFAULT = "zh"

_current = DEFAULT

_EXACT: dict[str, dict[str, str]] = {
    "en": {
        # 主题
        "暗夜琥珀": "Amber Night",
        "雾白浅色": "Mist Light",
        # 文件类型
        "图像文件": "Image files",
        "所有文件": "All files",
        "精灵文件": "Sprite files",
        # 帧条带
        "帧": "Frames",
        "导入": "Import",
        "删除帧": "Delete frame",
        "替换帧": "Replace frame",
        "空白帧": "Blank frame",
        "导入帧": "Import frame",
        # 菜单
        "新建…": "New…",
        "打开精灵…": "Open sprite…",
        "批量导入图像…": "Batch import images…",
        "保存": "Save",
        "另存为…": "Save as…",
        "选择目录…": "Choose folder…",
        "关闭文件": "Close file",
        "退出": "Exit",
        "顺时针旋转 90°": "Rotate 90° CW",
        "逆时针旋转 90°": "Rotate 90° CCW",
        "旋转 180°": "Rotate 180°",
        "水平翻转": "Flip horizontal",
        "垂直翻转": "Flip vertical",
        "色相 / 饱和度…": "Hue / Saturation…",
        "放大": "Zoom in",
        "缩小": "Zoom out",
        "适应窗口": "Fit to window",
        "重置平移": "Reset pan",
        "实际大小 100%": "Actual size 100%",
        "切换主题": "Switch theme",
        "关于 SpriteEdit": "About SpriteEdit",
        "文件": "File",
        "变换": "Transform",
        "滤镜": "Filter",
        "视图": "View",
        "关于": "Help",
        "语言": "Language",
        "简体中文": "简体中文",
        "한국어": "한국어",
        # 工具栏
        "新建": "New",
        "打开": "Open",
        "批量导入": "Batch import",
        "导出": "Export",
        "关闭": "Close",
        "主题": "Theme",
        "锁": "Lock",
        "帧数": "Frames",
        "撤销  Ctrl+Z": "Undo  Ctrl+Z",
        "缩放": "Zoom",
        "实际大小": "Actual size",
        # 空状态与画布
        "打开一个 .sprite 文件开始编辑": "Open a .sprite file to start editing",
        "Ctrl+O 打开　·　双击左侧文件　·　支持拖放":
            "Ctrl+O open  ·  Double-click a file on the left  ·  Drag and drop",
        "添加空白帧": "Add blank frame",
        "删除当前帧": "Delete current frame",
        "导出当前帧…": "Export current frame…",
        "水平翻转（当前帧）": "Flip horizontal (frame)",
        "垂直翻转（当前帧）": "Flip vertical (frame)",
        "色相 / 饱和度（当前帧）…": "Hue / Saturation (frame)…",
        # 目录侧栏
        "目录": "Folders",
        "刷新": "Refresh",
        "上一级": "Up",
        "双击打开　·　支持拖放": "Double-click or drop",
        "选择目录": "Choose folder",
        "无法读取目录": "Cannot read folder",
        "未选择目录": "No folder selected",
        "点击「打开」选择文件或文件夹": "Click Open to pick a folder",
        "该目录下没有可显示的文件": "No files in this folder",
        "打开文件…": "Open file…",
        "打开文件夹…": "Open folder…",
        # 通用提示
        "未加载图像": "No image loaded",
        "不支持的文件": "Unsupported file",
        "打开拖入文件失败": "Failed to open dropped file",
        "发生错误": "Error",
        "详情已写入日志：": "Details written to log: ",
        "一次仅打开第一个拖入的文件": "Only the first dropped file was opened",
        "未命名": "Untitled",
        "已锁": "Locked",
        "画布已锁定，拖动不会平移": "Canvas locked; dragging will not pan",
        "画布已解锁，可以拖动平移": "Canvas unlocked; drag to pan",
        "是": "Yes",
        "否": "No",
        "确定": "OK",
        "未保存的更改": "Unsaved changes",
        "当前修改尚未保存，是否继续？": "Your changes are not saved. Continue?",
        "无法打开精灵": "Cannot open sprite",
        # 新建对话框
        "新建 .sprite": "New .sprite",
        "新建 .sprite 文件": "New .sprite file",
        "设置单帧尺寸与帧数（初始为全透明），也可从图片直接新建。":
            "Set frame size and count (initially transparent), or create from an image.",
        "宽度": "Width",
        "高度": "Height",
        "从图片新建…": "New from image…",
        "选择图片后直接创建并导入": "Create and import directly from an image",
        "选择图片新建精灵": "Pick an image to create a sprite",
        "无法读取该图片。": "This image could not be read.",
        "请输入有效的整数。": "Enter a valid integer.",
        "宽度和高度需在 1 ~ 4096 之间。": "Width and height must be between 1 and 4096.",
        "帧数需在 1 ~ 200 之间。": "Frame count must be between 1 and 200.",
        "总宽度（宽度 × 帧数）不能超过 16384。":
            "Total width (width × frames) cannot exceed 16384.",
        "创建": "Create",
        "取消": "Cancel",
        # 文档与保存
        "尚未加载图像": "No image loaded",
        "请先打开精灵或导入一张图像。": "Open a sprite or import an image first.",
        "保存失败": "Save failed",
        "当前帧": "Current frame",
        "导出失败": "Export failed",
        "选择导出目录": "Choose export folder",
        # 导入
        "无法导入图像": "Cannot import image",
        "无法导入帧": "Cannot import frame",
        "尺寸不匹配": "Size mismatch",
        "尺寸不一致": "Inconsistent sizes",
        "所有选择的图像必须具有相同尺寸。":
            "All selected images must have the same size.",
        "没有可粘贴的帧": "No frames to paste",
        "请先按 Ctrl+C 复制当前帧。": "Press Ctrl+C to copy a frame first.",
        "无法删除帧": "Cannot delete frame",
        "当前文件只有一帧，无法删除。": "The current file has only one frame.",
        "至少要保留一帧。": "At least one frame must remain.",
        "无法只旋转当前帧": "Cannot rotate only the current frame",
        "多帧文件中 90° 旋转会改变单帧尺寸，无法只作用于一帧。\n"
        "请使用“变换”菜单旋转全部帧，或右键旋转 180°/翻转。":
            "Rotating 90° in a multi-frame file changes the frame size, "
            "so it cannot apply to one frame only.\n"
            "Use the Transform menu to rotate all frames, "
            "or right-click to rotate 180° / flip.",
        "批量导入完成": "Batch import finished",
        "批量导出完成": "Batch export finished",
        "已水平翻转": "Flipped horizontally",
        "已垂直翻转": "Flipped vertically",
        # 色相 / 饱和度
        "色相 / 饱和度": "Hue / Saturation",
        "全部帧": "All frames",
        "当前图像": "Current image",
        "实时预览，确认后应用到": "Live preview; applied when confirmed",
        "色相": "Hue",
        "饱和度": "Saturation",
        "亮度": "Brightness",
        "重置": "Reset",
        "图像": "Image",
        "已旋转": "Rotated",
        # 关于
        "SpriteEdit 2.0\n"
        "作者：七七\n\n"
        ".sprite 精灵编辑器：\n"
        "• 读取 SpA1 v31（RGBA）与 v61（DXT5）\n"
        "• 保存 v31 并自动生成 .lowend.sprite\n"
        "• 帧条带导入 / 导出、旋转、翻转、色相调整":
            "SpriteEdit 2.0\n"
            "Author: 七七\n\n"
            "Sprite editor for .sprite files:\n"
            "• Read SpA1 v31 (RGBA) and v61 (DXT5)\n"
            "• Save v31 and generate .lowend.sprite automatically\n"
            "• Frame strip import / export, rotate, flip, hue adjustment",
    },
    "ko": {
        "暗夜琥珀": "앰버 나이트",
        "雾白浅色": "미스트 라이트",
        "图像文件": "이미지 파일",
        "所有文件": "모든 파일",
        "精灵文件": "스프라이트 파일",
        "帧": "프레임",
        "导入": "가져오기",
        "删除帧": "프레임 삭제",
        "替换帧": "프레임 교체",
        "空白帧": "빈 프레임",
        "导入帧": "프레임 가져오기",
        "新建…": "새로 만들기…",
        "打开精灵…": "스프라이트 열기…",
        "批量导入图像…": "이미지 일괄 가져오기…",
        "保存": "저장",
        "另存为…": "다른 이름으로 저장…",
        "选择目录…": "폴더 선택…",
        "关闭文件": "파일 닫기",
        "退出": "종료",
        "顺时针旋转 90°": "시계 방향 90° 회전",
        "逆时针旋转 90°": "반시계 방향 90° 회전",
        "旋转 180°": "180° 회전",
        "水平翻转": "좌우 뒤집기",
        "垂直翻转": "상하 뒤집기",
        "色相 / 饱和度…": "색조 / 채도…",
        "放大": "확대",
        "缩小": "축소",
        "适应窗口": "창에 맞추기",
        "重置平移": "이동 초기화",
        "实际大小 100%": "실제 크기 100%",
        "切换主题": "테마 전환",
        "关于 SpriteEdit": "SpriteEdit 정보",
        "文件": "파일",
        "变换": "변형",
        "滤镜": "필터",
        "视图": "보기",
        "关于": "도움말",
        "语言": "언어",
        "简体中文": "简体中文",
        "한국어": "한국어",
        "新建": "새로 만들기",
        "打开": "열기",
        "批量导入": "일괄 가져오기",
        "导出": "내보내기",
        "关闭": "닫기",
        "主题": "테마",
        "锁": "잠금",
        "帧数": "프레임",
        "撤销  Ctrl+Z": "실행 취소  Ctrl+Z",
        "缩放": "확대/축소",
        "实际大小": "실제 크기",
        "打开一个 .sprite 文件开始编辑": ".sprite 파일을 열어 편집을 시작하세요",
        "Ctrl+O 打开　·　双击左侧文件　·　支持拖放":
            "Ctrl+O 열기  ·  왼쪽 파일 더블클릭  ·  드래그 앤 드롭",
        "添加空白帧": "빈 프레임 추가",
        "删除当前帧": "현재 프레임 삭제",
        "导出当前帧…": "현재 프레임 내보내기…",
        "水平翻转（当前帧）": "좌우 뒤집기 (프레임)",
        "垂直翻转（当前帧）": "상하 뒤집기 (프레임)",
        "色相 / 饱和度（当前帧）…": "색조 / 채도 (프레임)…",
        "目录": "폴더",
        "刷新": "고침",
        "上一级": "상위 폴더",
        "双击打开　·　支持拖放": "더블클릭으로 열기  ·  드래그 앤 드롭",
        "选择目录": "폴더 선택",
        "无法读取目录": "폴더를 읽을 수 없습니다",
        "未选择目录": "선택된 폴더 없음",
        "点击「打开」选择文件或文件夹": "열기를 눌러 파일 또는 폴더 선택",
        "该目录下没有可显示的文件": "이 폴더에 표시할 파일이 없습니다",
        "打开文件…": "파일 열기…",
        "打开文件夹…": "폴더 열기…",
        "未加载图像": "이미지가 없습니다",
        "不支持的文件": "지원하지 않는 파일",
        "打开拖入文件失败": "끌어온 파일을 열지 못했습니다",
        "发生错误": "오류",
        "详情已写入日志：": "자세한 내용은 로그에 기록되었습니다: ",
        "一次仅打开第一个拖入的文件": "끌어온 첫 번째 파일만 열었습니다",
        "未命名": "제목 없음",
        "已锁": "잠김",
        "画布已锁定，拖动不会平移": "캔버스가 잠겨 드래그해도 이동하지 않습니다",
        "画布已解锁，可以拖动平移": "캔버스 잠금을 해제했습니다. 드래그하여 이동하세요",
        "是": "예",
        "否": "아니오",
        "确定": "확인",
        "未保存的更改": "저장되지 않은 변경",
        "当前修改尚未保存，是否继续？": "변경 사항이 저장되지 않았습니다. 계속할까요?",
        "无法打开精灵": "스프라이트를 열 수 없습니다",
        "新建 .sprite": "새 .sprite",
        "新建 .sprite 文件": "새 .sprite 파일",
        "设置单帧尺寸与帧数（初始为全透明），也可从图片直接新建。":
            "프레임 크기와 개수를 설정합니다(처음에는 투명). 이미지에서 직접 만들 수도 있습니다.",
        "宽度": "너비",
        "高度": "높이",
        "从图片新建…": "이미지에서 새로 만들기…",
        "选择图片后直接创建并导入": "이미지를 선택해 바로 만들고 가져옵니다",
        "选择图片新建精灵": "스프라이트를 만들 이미지 선택",
        "无法读取该图片。": "이 이미지를 읽을 수 없습니다.",
        "请输入有效的整数。": "유효한 정수를 입력하세요.",
        "宽度和高度需在 1 ~ 4096 之间。": "너비와 높이는 1 ~ 4096 사이여야 합니다.",
        "帧数需在 1 ~ 200 之间。": "프레임 수는 1 ~ 200 사이여야 합니다.",
        "总宽度（宽度 × 帧数）不能超过 16384。":
            "전체 너비(너비 × 프레임 수)는 16384를 초과할 수 없습니다.",
        "创建": "만들기",
        "取消": "취소",
        "尚未加载图像": "이미지가 없습니다",
        "请先打开精灵或导入一张图像。": "먼저 스프라이트를 열거나 이미지를 가져오세요.",
        "保存失败": "저장 실패",
        "当前帧": "현재 프레임",
        "导出失败": "내보내기 실패",
        "选择导出目录": "내보낼 폴더 선택",
        "无法导入图像": "이미지를 가져올 수 없습니다",
        "无法导入帧": "프레임을 가져올 수 없습니다",
        "尺寸不匹配": "크기 불일치",
        "尺寸不一致": "크기가 일치하지 않습니다",
        "所有选择的图像必须具有相同尺寸。":
            "선택한 모든 이미지의 크기가 같아야 합니다.",
        "没有可粘贴的帧": "붙여넣을 프레임이 없습니다",
        "请先按 Ctrl+C 复制当前帧。": "먼저 Ctrl+C로 프레임을 복사하세요.",
        "无法删除帧": "프레임을 삭제할 수 없습니다",
        "当前文件只有一帧，无法删除。": "현재 파일에는 프레임이 하나뿐입니다.",
        "至少要保留一帧。": "프레임을 최소 하나 남겨야 합니다.",
        "无法只旋转当前帧": "현재 프레임만 회전할 수 없습니다",
        "多帧文件中 90° 旋转会改变单帧尺寸，无法只作用于一帧。\n"
        "请使用“变换”菜单旋转全部帧，或右键旋转 180°/翻转。":
            "여러 프레임 파일에서 90° 회전은 프레임 크기를 바꾸므로 "
            "한 프레임에만 적용할 수 없습니다.\n"
            "변형 메뉴에서 전체 프레임을 회전하거나 "
            "마우스 오른쪽 버튼으로 180° 회전/뒤집기를 사용하세요.",
        "批量导入完成": "일괄 가져오기 완료",
        "批量导出完成": "일괄 내보내기 완료",
        "已水平翻转": "좌우로 뒤집었습니다",
        "已垂直翻转": "상하로 뒤집었습니다",
        "色相 / 饱和度": "색조 / 채도",
        "全部帧": "모든 프레임",
        "当前图像": "현재 이미지",
        "实时预览，确认后应用到": "실시간 미리보기, 확인 후 적용",
        "色相": "색조",
        "饱和度": "채도",
        "亮度": "밝기",
        "重置": "초기화",
        "图像": "이미지",
        "已旋转": "회전됨",
        "SpriteEdit 2.0\n"
        "作者：七七\n\n"
        ".sprite 精灵编辑器：\n"
        "• 读取 SpA1 v31（RGBA）与 v61（DXT5）\n"
        "• 保存 v31 并自动生成 .lowend.sprite\n"
        "• 帧条带导入 / 导出、旋转、翻转、色相调整":
            "SpriteEdit 2.0\n"
            "제작자: 七七\n\n"
            ".sprite 스프라이트 편집기:\n"
            "• SpA1 v31(RGBA) 및 v61(DXT5) 읽기\n"
            "• v31 저장 시 .lowend.sprite 자동 생성\n"
            "• 프레임 스트립 가져오기 / 내보내기, 회전, 뒤집기, 색조 조정",
    },
}

# (中文模板, 英文, 韩文)；模板中的 {0} {1} 按出现顺序对应捕获组
_TEMPLATES: list[tuple[str, str, str]] = [
        ("{0} 个文件 · 双击打开", "{0} files · double-click to open",
         "{0}개 파일 · 더블클릭으로 열기"),
        ("帧 {0} / {1}  已选 {2} 帧", "Frame {0} / {1}  {2} selected",
         "프레임 {0} / {1}  {2}개 선택"),
        ("帧 {0} / {1}", "Frame {0} / {1}", "프레임 {0} / {1}"),
        (" 选{0}", " {0} selected", " {0}개 선택"),
        ("  已选 {0} 帧", "  {0} selected", "  {0}개 선택"),
        ("{0} × {1}   单帧 {2} × {3}", "{0} × {1}   frame {2} × {3}",
         "{0} × {1}   프레임 {2} × {3}"),
        ("已切换到目录 {0}", "Switched to {0}", "{0}(으)로 이동했습니다"),
        ("已切换为{0}主题", "Theme: {0}", "테마: {0}"),
        ("已移动帧 {0} → {1}", "Moved frame {0} → {1}", "프레임 {0} → {1} 이동"),
        ("已打开 {0} · v{1} ({2})", "Opened {0} · v{1} ({2})",
         "{0} 열림 · v{1} ({2})"),
        ("已新建 {0}×{1} 精灵并导入图片",
         "Created {0}×{1} sprite and imported image",
         "{0}×{1} 스프라이트를 만들고 이미지를 가져왔습니다"),
        ("已新建 {0}×{1} · {2} 帧的空白精灵",
         "Created blank {0}×{1} sprite · {2} frames",
         "빈 {0}×{1} 스프라이트 생성 · {2} 프레임"),
        ("已保存 {0} 与 {1}", "Saved {0} and {1}", "{0} 및 {1} 저장됨"),
        ("已批量导入 {0} 帧", "Batch imported {0} frames",
         "{0} 프레임 일괄 가져옴"),
        ("已导出 {0} 帧", "Exported {0} frames", "{0} 프레임 내보냄"),
        ("已导出帧 {0}", "Exported frame {0}", "프레임 {0} 내보냄"),
        ("已导出 {0}", "Exported {0}", "{0} 내보냄"),
        ("已导入帧 {0}（替换原内容）",
         "Imported into frame {0} (content replaced)",
         "프레임 {0}에 가져옴 (내용 교체)"),
        ("已导入帧 {0} / {1}", "Imported frame {0} / {1}",
         "프레임 {0} / {1} 가져옴"),
        ("已导入 {0}（{1}×{2}）", "Imported {0} ({1}×{2})",
         "{0} 가져옴 ({1}×{2})"),
        ("已复制 {0} 帧", "Copied {0} frames", "{0} 프레임 복사됨"),
        ("已复制帧 {0}", "Copied frame {0}", "프레임 {0} 복사됨"),
        ("已粘贴 {0} 帧", "Pasted {0} frames", "{0} 프레임 붙여넣음"),
        ("已合成 {0} 帧 · 单帧 {1}×{2}", "Composed {0} frames · frame {1}×{2}",
         "{0} 프레임 합성 · 프레임 {1}×{2}"),
        ("已旋转 {0}°{1}", "Rotated {0}°{1}", "{0}° 회전{1}"),
        ("已旋转{0} {1}°", "Rotated {1}° ({0})", "{0} {1}° 회전"),
        ("（全部 {0} 帧）", " (all {0} frames)", " (전체 {0} 프레임)"),
        ("已撤销（还可撤销 {0} 步）", "Undone ({0} steps left)",
         "실행 취소됨 ({0}단계 남음)"),
        ("已插入空白帧（{0} / {1}）", "Inserted blank frame ({0} / {1})",
         "빈 프레임 삽입 ({0} / {1})"),
        ("已删除帧 {0}（剩余 {1} 帧）", "Deleted frame {0} ({1} left)",
         "프레임 {0} 삭제 ({1} 남음)"),
        ("已删除 {0} 帧（剩余 {1} 帧）", "Deleted {0} frames ({1} left)",
         "{0} 프레임 삭제 ({1} 남음)"),
        ("已应用色相 / 饱和度调整{0}", "Applied hue / saturation{0}",
         "색조 / 채도 조정 적용{0}"),
        ("该图像尺寸为 {0}×{1}，当前帧需要 {2}×{3} 的图像。",
         "This image is {0}×{1}; the current frame needs {2}×{3}.",
         "이 이미지는 {0}×{1}이며, 현재 프레임에는 {2}×{3} 이미지가 필요합니다."),
        ("当前帧需要 {0}×{1}，其中 {2} 张尺寸不符（首张为 {3}×{4}）。",
         "The current frame needs {0}×{1}; {2} image(s) do not match "
         "(first is {3}×{4}).",
         "현재 프레임에는 {0}×{1}이 필요합니다. {2}장이 크기가 다릅니다"
         "(첫 장은 {3}×{4})."),
        ("复制的帧为 {0}×{1}，当前帧需要 {2}×{3}。",
         "Copied frames are {0}×{1}; the current frame needs {2}×{3}.",
         "복사한 프레임은 {0}×{1}이며, 현재 프레임에는 {2}×{3}이 필요합니다."),
        ("已转换 {0} 张图像为 .sprite。\n失败：{1}",
         "Converted {0} image(s) to .sprite.\nFailed: {1}",
         "{0}장의 이미지를 .sprite로 변환했습니다.\n실패: {1}"),
        ("已转换 {0} 张图像为 .sprite。", "Converted {0} image(s) to .sprite.",
         "{0}장의 이미지를 .sprite로 변환했습니다."),
        ("已将 {0} 个精灵导出为 BMP。\n失败：{1}",
         "Exported {0} sprite(s) to BMP.\nFailed: {1}",
         "{0}개의 스프라이트를 BMP로 내보냈습니다.\n실패: {1}"),
        ("已将 {0} 个精灵导出为 BMP。", "Exported {0} sprite(s) to BMP.",
         "{0}개의 스프라이트를 BMP로 내보냈습니다."),
        ("以下文件无法读取：{0}", "These files could not be read: {0}",
         "다음 파일을 읽을 수 없습니다: {0}"),
]


def get_language() -> str:
    return _current


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else DEFAULT


_SLOT = re.compile(r"\{(\d+)\}")


def _match(pattern: str, target: str, text: str) -> str | None:
    parts = _SLOT.split(pattern)
    literals = parts[0::2]
    if len(literals) == 1:
        return None
    regex = "^" + "(.+?)".join(re.escape(p) for p in literals) + "$"
    found = re.match(regex, text, re.S)
    if not found:
        return None
    return _SLOT.sub(lambda m: found.group(int(m.group(1)) + 1), target)


def t(text: str) -> str:
    """翻译静态文案或带数字的整句；未命中时原样返回。"""
    if not text or _current == DEFAULT:
        return text
    hit = _EXACT.get(_current, {}).get(text)
    if hit is not None:
        return hit
    for zh, en, ko in _TEMPLATES:
        target = en if _current == "en" else ko
        out = _match(zh, target, text)
        if out is not None:
            return out
    return text
