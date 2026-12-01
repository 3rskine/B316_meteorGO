from __future__ import annotations

import datetime
import json
import logging
import os
import re
import sys
from pathlib import Path as path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from PySide6.QtCore import QEvent as qevent, QObject as qobject
from PySide6.QtWidgets import QAbstractSlider as qabstractslider, QAbstractSpinBox as qabstractspinbox
from PySide6.QtCore import QPoint as qpoint, QRect as qrect, QRectF as qrectf, Qt as qt, QThread as qthread, QTimer as qtimer, Signal as signal
from PySide6.QtGui import QBrush as qbrush, QColor as qcolor, QFont as qfont, QFontMetrics as qfontmetrics, QImage as qimage, QPainter as qpainter, QPainterPath as qpainterpath, QPen as qpen, QPixmap as qpixmap, QRegion as qregion
from PySide6.QtWidgets import (
    QApplication as qapplication,
    QCheckBox as qcheckbox,
    QComboBox as qcombobox,
    QDialog as qdialog,
    QFileDialog as qfiledialog,
    QFormLayout as qformlayout,
    QFrame as qframe,
    QGraphicsEllipseItem as qgraphicsellipseitem,
    QGraphicsLineItem as qgraphicslineitem,
    QGraphicsPixmapItem as qgraphicspixmapitem,
    QGraphicsRectItem as qgraphicsrectitem,
    QGraphicsScene as qgraphicsscene,
    QGraphicsTextItem as qgraphicstextitem,
    QGraphicsView as qgraphicsview,
    QGridLayout as qgridlayout,
    QHBoxLayout as qhboxlayout,
    QLabel as qlabel,
    QLineEdit as qlineedit,
    QMainWindow as qmainwindow,
    QMessageBox as qmessagebox,
    QProgressBar as qprogressbar,
    QPushButton as qpushbutton,
    QScrollArea as qscrollarea,
    QSlider as qslider,
    QSpinBox as qspinbox,
    QSplitter as qsplitter,
    QTextEdit as qtextedit,
    QVBoxLayout as qvboxlayout,
    QWidget as qwidget,
)

APP_DIR = path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
import review_store as rs  # noqa: E402

# ── 使用者設定（介面大小、是否看過教學、標注者）────────────────
SETTINGS_PATH = APP_DIR / "user_settings.json"


def load_settings() -> Dict:
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(**changes) -> None:
    data = {**load_settings(), **changes}
    try:
        SETTINGS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        logging.warning(f"無法寫入設定：{exc}")


# 介面縮放：整個介面（文字、圖示、間距）一起等比例放大。
# 改 user_settings.json 的 ui_scale 即可調整（1.0 = 原始大小）
FONT_SCALE = LAYOUT_SCALE = float(load_settings().get("ui_scale", 1.25))
_SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)(pt|px|fx)")


def px(v: float) -> int:
    """跟著文字一起放大的尺寸：裝文字或圖示的按鈕、標籤寬度。"""
    return int(round(v * FONT_SCALE))


def lx(v: float) -> int:
    """版面尺寸：間距、留白、面板寬度，只微調。"""
    return int(round(v * LAYOUT_SCALE))


def css(sheet: str) -> str:
    """樣式表單位：pt 依文字縮放；fx 是「跟文字一起縮放的 px」（勾選框、滑桿把手等圖示）；
    px 依版面縮放，1px 細線維持 1px。"""
    def scale(m):
        v, unit = float(m.group(1)), m.group(2)
        if unit == "pt":
            return f"{v * FONT_SCALE:g}pt"
        if unit == "fx":
            return f"{int(round(v * FONT_SCALE))}px"
        return m.group(0) if v <= 1 else f"{int(round(v * LAYOUT_SCALE))}px"
    return _SIZE_RE.sub(scale, sheet)


# 所有 setStyleSheet 都經過 css()，樣式表裡照常寫 1 倍大小即可
_qwidget_set_style_sheet = qwidget.setStyleSheet
qwidget.setStyleSheet = lambda self, sheet: _qwidget_set_style_sheet(self, css(sheet))

APP_TITLE = "B316 流星標註"

# ── 配色 ────────────────────────────────────────────────────────
C_BG, C_PANEL, C_CARD, C_BORDER = "#0b0f14", "#10161d", "#151c25", "#243041"
# 側欄專用色階
S_BG, S_CARD, S_CARD_BORDER, S_HEAD, S_HEAD_HOVER, S_HEAD_IDLE, S_INPUT = (
    "#14171c", "#1d2128", "#2b313b", "#1b2d4a", "#22395e", "#1a1f27", "#11141a")
C_TEXT, C_MUTED, C_ACCENT = "#d7e0ea", "#7d8b9c", "#4c9aff"
BUCKET_COLORS = {"ready": "#2ea043", "negative": "#768390", "needs_rebox": "#d29922", "undefined": "#a371f7"}
BUCKET_SHORT = {"ready": "可以訓練", "negative": "背景", "needs_rebox": "要重標", "undefined": "待確認"}
AGREEMENT_COLORS = {
    "agree": "#2ea043", "disagree": "#f85149", "yolo_only": "#d29922", "xml_only": "#d29922",
    "both_empty": "#768390", "no_yolo": "#7d8b9c",
}

color_original = qcolor(0, 220, 100)
color_new_box = qcolor(255, 80, 80)
color_yolo_box = qcolor(76, 154, 255)
color_xml_box = qcolor(255, 193, 7)

EXAMPLE_DIR = APP_DIR / "範例資料"
EXAMPLE_OUTPUT = EXAMPLE_DIR / "輸出"   # 教學固定用的輸出資料夾

ARROW_SVG = (APP_DIR / "assets" / "chevron_down.svg").as_posix()
SWITCH_ON_SVG = (APP_DIR / "assets" / "switch_on.svg").as_posix()
SWITCH_OFF_SVG = (APP_DIR / "assets" / "switch_off.svg").as_posix()

dark_style = f"""
QMainWindow, QWidget {{
    background-color: {C_BG}; color: {C_TEXT};
    font-family: 'Microsoft JhengHei UI', 'Microsoft JhengHei', 'Segoe UI', sans-serif; font-size: 9pt;
}}
QWidget#sidebar {{ background-color: {S_BG}; }}
QWidget#sidebar QLineEdit, QWidget#sidebar QSpinBox, QWidget#sidebar QComboBox {{
    background-color: {S_INPUT}; border-color: {S_CARD_BORDER}; }}
QPushButton {{
    background-color: #1b2430; border: 1px solid {C_BORDER}; border-radius: 7px;
    padding: 6px 12px; color: {C_TEXT}; min-height: 24px;
}}
QPushButton:hover {{ background-color: #223044; border-color: {C_ACCENT}; }}
QPushButton:pressed {{ background-color: #131a23; }}
QPushButton:disabled {{ color: #4b5868; border-color: #1c2531; }}
QPushButton[variant="primary"] {{ background-color: #1f6feb; border-color: #1f6feb; color: white; font-weight: 700; }}
QPushButton[variant="primary"]:hover {{ background-color: #388bfd; }}
QPushButton[variant="soft"] {{ background-color: #14283f; border-color: #1f4a7a; color: #8ec5ff; font-weight: 600; }}
QPushButton[variant="danger"] {{ background-color: #3a1618; border-color: #6e2a2e; color: #ffaba8; }}
QPushButton[variant="ghost"] {{ background-color: transparent; border-color: transparent; color: {C_MUTED}; }}
QPushButton[variant="ghost"]:hover {{ color: {C_TEXT}; border-color: {C_BORDER}; }}
QPushButton:checked {{ background-color: #14283f; border-color: {C_ACCENT}; color: #8ec5ff; }}
QLineEdit, QSpinBox, QComboBox {{
    background-color: #0f151c; border: 1px solid {C_BORDER}; border-radius: 6px;
    padding: 3px 8px; color: {C_TEXT};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {C_ACCENT}; }}
QSpinBox QLineEdit {{ padding: 0; border: none; background: transparent; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; border-left: 1px solid {C_BORDER}; width: 24px; }}
QComboBox::down-arrow {{ image: url({ARROW_SVG}); width: 10px; height: 10px; }}
QComboBox {{ padding-right: 28px; }}
QProgressBar#reviewBar {{ background: #1b2430; border-radius: 6px; color: #e6edf3; font-weight: 700; text-align: center; }}
QProgressBar#reviewBar::chunk {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1f6feb,stop:1 #3fb9a8); border-radius: 6px; }}
QComboBox QAbstractItemView {{ background: {C_CARD}; border: 1px solid {C_BORDER}; selection-background-color: #1f6feb; }}
QCheckBox {{ spacing: 6px; color: {C_TEXT}; background: transparent; }}
QSlider {{ background: transparent; }}
QCheckBox::indicator {{ width: 15fx; height: 15fx; border-radius: 4px; border: 1px solid #3b4a5e; background: #0f151c; }}
QCheckBox::indicator:checked {{ background: #1f6feb; border-color: #1f6feb; }}
QCheckBox#switch::indicator {{ width: 40fx; height: 22fx; border: none; background: transparent; image: url({SWITCH_OFF_SVG}); }}
QCheckBox#switch::indicator:checked {{ image: url({SWITCH_ON_SVG}); }}
QLabel {{ color: {C_TEXT}; background: transparent; }}
QLabel[muted="true"] {{ color: {C_MUTED}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2b3848; border-radius: 4px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: {C_ACCENT}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QTextEdit {{ background: #0c1117; border: 1px solid {C_BORDER}; border-radius: 8px; color: {C_MUTED};
            font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 8.5pt; }}
QSlider::groove:horizontal {{ background: #243041; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {C_ACCENT}; width: 14fx; height: 14fx; margin: -5fx 0; border-radius: 7fx; }}
QSlider::sub-page:horizontal {{ background: #1f6feb; border-radius: 2px; }}
QProgressBar {{ background: #1b2430; border: none; border-radius: 4px; color: transparent; }}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1f6feb,stop:1 #3fb9a8); border-radius: 4px;
}}
QSplitter::handle {{ background: {C_BORDER}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QFrame#section {{ background: {S_CARD}; border: 1px solid {S_CARD_BORDER}; border-radius: 12px; }}
QWidget#sectionBody, QWidget#switchRow {{ background: transparent; }}
QPushButton#sectionHeader {{
    background: {S_HEAD}; border: none; border-bottom: 1px solid #2c4a75;
    border-top-left-radius: 12px; border-top-right-radius: 12px; border-bottom-left-radius: 0; border-bottom-right-radius: 0;
    padding: 9px; font-size: 10pt; font-weight: 700; color: #e6edf3; text-align: center;
}}
QPushButton#sectionHeader:!checked {{ background: {S_HEAD_IDLE}; border-bottom: none; border-radius: 12px; color: {C_MUTED}; }}
QPushButton#sectionHeader:hover {{ background: {S_HEAD_HOVER}; color: #e6edf3; }}
QFrame#videoPane {{ background: {C_PANEL}; border: 1px solid {C_BORDER}; border-radius: 10px; }}
QFrame#headerBar, QFrame#actionBar {{ background: {C_PANEL}; border: 1px solid {C_BORDER}; border-radius: 10px; }}
QToolTip {{ background: {C_CARD}; color: {C_TEXT}; border: 1px solid {C_BORDER}; padding: 4px; }}
"""

_log_dir = APP_DIR / "system_logs"
_log_dir.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(message)s",
    handlers=[
        logging.FileHandler(_log_dir / f"Session_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)


def rgba(hex_color: str, alpha: float) -> str:
    # Qt 的 8 碼 hex 是 #AARRGGBB，用 rgba() 才不會把顏色讀錯
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


def chip_style(color: str, filled: bool = False) -> str:
    base = "border-radius:11px; padding:3px 10px; min-height:18px;"
    if filled:
        return f"background:{color}; color:white; font-weight:700; {base}"
    return (f"background:{rgba(color, 0.14)}; color:{color}; border:1px solid {rgba(color, 0.45)};"
            f" font-weight:600; {base}")


# 教學內容。格式：「# 小標」、「- 條列」、「> 補充（灰色小字）」、`程式字`，其他是一般段落
TUTORIAL = [
    ("s1", "第一步-選擇來源資料夾",
     "按「📂 選擇資料夾」，選 `範例資料` 這個**大資料夾**。\n"
     "# 裡面要有\n"
     "- `XML`　流星軌跡\n"
     "- `Images`　*P.bmp 圖片\n"
     "- `AVI`　原始影片（可以沒有）\n"
     "> 不要點進 XML 或 Images。自己的資料也照這樣放。"),
    ("s2", "第二步-選擇輸出位置",
     "按「📁 輸出」，選 `範例資料\\輸出`。\n"
     "> 標籤、分類好的圖片、審查紀錄都會存在這裡。"),
    ("s3", "第三步-預框選",
     "# 🟨 XML 框\n"
     "- 用 XML 軌跡畫框，選好資料夾就有\n"
     "# 🟦 YOLO 框\n"
     "- 按「▶ YOLO 預框選全部圖片」，模型已經設好\n"
     "> 兩種框都只是輔助，不一定準。"),
    ("s4", "第四步-用開關選要用哪種框",
     "- XML、YOLO **一次只能開一個**（快捷鍵 X／Y）\n"
     "- 開著的那種框，按 W 就存成標籤\n"
     "- 都關掉＝自己在圖上拖框\n"
     "> 自己畫的框永遠優先。"),
    ("light", "第五步-看不清楚就調亮",
     "按「稍微調亮」或「大幅調亮」，影片也一起變。\n"
     "- 還可以用滑桿微調；「原圖」恢復\n"
     "- 右邊的齒輪按鈕可以設定兩個按鈕**各自的數值**，存了之後每次按都一樣\n"
     "> 只影響畫面，存檔用的還是原圖。"),
    ("s5", "第六步-按 W／E／S／Q 分類",
     "- **W**　框正確 → 可以訓練\n"
     "- **E**　沒有流星 → 背景\n"
     "- **S**　框不對 → 要重標\n"
     "- **Q**　看不出來 → 待確認（不打包）\n"
     "> 按完自動存檔並跳下一張。把 5 張都分完。"),
    ("s6", "第七步-看審查進度",
     "- 進度條：看了幾張、還要多久\n"
     "- 色塊：每一類幾張\n"
     "- 審查順序選「爭議優先」，XML 和 YOLO 不一致的圖排前面\n"
     "> 中途關掉沒關係，下次會接著做。"),
    ("s7", "第八步-打包成訓練檔",
     "在「5 · 輸出」按「📦 打包資料集」。\n"
     "# 產出\n"
     "- `images\\` `labels\\`　圖片和框（train／val）\n"
     "- `data.yaml`　訓練設定\n"
     "> 只打包「可以訓練」和「背景」。"),
]


def tutorial_html(text: str) -> str:
    """把教學文字的小格式轉成 QLabel 能顯示的 HTML。"""
    import html as _html
    import re as _re

    def inline(t: str) -> str:
        t = _html.escape(t)
        t = _re.sub(r"\*\*(.+?)\*\*", r"<b style='color:#ffffff'>\1</b>", t)
        return _re.sub(r"`(.+?)`", r"<span style='font-family:Consolas; color:#79c0ff'>\1</span>", t)

    out = []
    for line in text.split("\n"):
        if line.startswith("# "):
            out.append(f"<div style='margin-top:10px; color:{C_ACCENT}; font-weight:800; font-size:12.5pt'>{inline(line[2:])}</div>")
        elif line.startswith("- "):
            out.append(f"<div style='margin-left:6px; margin-top:3px'>•&nbsp;&nbsp;{inline(line[2:])}</div>")
        elif line.startswith("> "):
            out.append(f"<div style='margin-top:10px; color:{C_MUTED}; font-size:11pt'>{inline(line[2:])}</div>")
        else:
            out.append(f"<div style='margin-top:2px'>{inline(line)}</div>")
    return "".join(out)


# 三個滑桿的範圍（固定，不給使用者改）
BRIGHT_RANGE, CONTRAST_RANGE, GAMMA_RANGE = (-200, 200), (-120, 120), (10, 500)
# 「稍微調亮」「大幅調亮」的預設值：(亮度, 對比, 暗部提亮%)。⚙ 可以改，存在 user_settings.json 的 presets
PRESET_DEFAULTS = {"weak": [0, 20, 150], "strong": [0, 50, 250]}
PRESET_NAMES = {"weak": "稍微調亮", "strong": "大幅調亮"}


def load_presets() -> Dict[str, List[int]]:
    saved = load_settings().get("presets", {})
    return {k: list(saved.get(k, v)) for k, v in PRESET_DEFAULTS.items()}


class PresetSettingsDialog(qdialog):
    """⚙ 設定「稍微調亮」「大幅調亮」各自代表的三個滑桿值。拖滑桿時畫面會即時預覽。"""

    ROWS = [("亮度", BRIGHT_RANGE, ""), ("對比", CONTRAST_RANGE, ""), ("暗部提亮", GAMMA_RANGE, "%")]

    def __init__(self, presets: Dict[str, List[int]], preview, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle("調亮按鈕設定")
        self.setMinimumWidth(lx(460))
        self.preview = preview            # (亮度, 對比, 暗部) -> 套到畫面上
        self.sliders: Dict[str, List[qslider]] = {}
        lay = qvboxlayout(self)
        lay.setContentsMargins(lx(20), px(16), px(20), px(14))
        tip = qlabel("拖滑桿會直接在圖上預覽。按「儲存」後，之後按這兩個按鈕就會套用這裡的數值。")
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{C_MUTED}; font-size:8.5pt;")
        lay.addWidget(tip)
        for key in ("weak", "strong"):
            head = qhboxlayout()
            h = qlabel(PRESET_NAMES[key])
            h.setStyleSheet(f"color:{C_ACCENT}; font-size:10.5pt; font-weight:800; margin-top:8px;")
            take = qpushbutton("用目前畫面的數值")
            take.setProperty("variant", "ghost")
            take.clicked.connect(lambda _c=False, k=key: self._set(k, current()))
            head.addWidget(h)
            head.addStretch()
            head.addWidget(take)
            lay.addLayout(head)
            form = qformlayout()
            form.setVerticalSpacing(lx(4))
            self.sliders[key] = []
            for (name, (lo, hi), unit), v in zip(self.ROWS, presets[key]):
                sl = qslider(qt.Horizontal)
                sl.setRange(lo, hi)
                sl.setValue(int(v))
                val = qlabel(f"{v}{unit}")
                val.setFixedWidth(lx(52))
                val.setAlignment(qt.AlignRight | qt.AlignVCenter)
                sl.valueChanged.connect(lambda x, l=val, u=unit: l.setText(f"{x}{u}"))
                sl.valueChanged.connect(lambda _x, k=key: self._preview(k))
                row = qhboxlayout()
                row.addWidget(sl, 1)
                row.addWidget(val)
                form.addRow(name, row)
                self.sliders[key].append(sl)
            lay.addLayout(form)
        btns = qhboxlayout()
        reset = qpushbutton("恢復預設")
        reset.setProperty("variant", "ghost")
        reset.clicked.connect(lambda: [self._set(k, v) for k, v in PRESET_DEFAULTS.items()])
        cancel = qpushbutton("取消")
        cancel.clicked.connect(self.reject)
        ok = qpushbutton("儲存")
        ok.setProperty("variant", "primary")
        ok.clicked.connect(self.accept)
        btns.addWidget(reset)
        btns.addStretch()
        btns.addWidget(cancel)
        btns.addWidget(ok)
        lay.addSpacing(lx(10))
        lay.addLayout(btns)

    def _set(self, key: str, values) -> None:
        for sl, v in zip(self.sliders[key], values):
            sl.setValue(int(v))
        self._preview(key)

    def _preview(self, key: str) -> None:
        self.preview(*[sl.value() for sl in self.sliders[key]])

    def values(self) -> Dict[str, List[int]]:
        return {k: [sl.value() for sl in sls] for k, sls in self.sliders.items()}


class ChapterDialog(qdialog):
    """看過教學之後再按「教學」：列出章節，點哪一章就從那一章開始引導。回傳 100 + 章節編號。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("教學章節")
        self.setMinimumWidth(lx(420))
        lay = qvboxlayout(self)
        lay.setContentsMargins(lx(20), px(18), px(20), px(16))
        lay.setSpacing(lx(8))
        head = qlabel("📖  想複習哪一段？")
        head.setStyleSheet("font-size:13pt; font-weight:800; color:#e6edf3;")
        lay.addWidget(head)
        for i, (_k, title, _t) in enumerate(TUTORIAL, 1):
            num, _, name = title.partition("-")
            b = qpushbutton(f"{num}　{name}")
            b.setStyleSheet("text-align:left; padding:9px 14px;")
            b.clicked.connect(lambda _c=False, i=i: self.done(100 + i))
            lay.addWidget(b)
        row = qhboxlayout()
        restart = qpushbutton("▶ 從頭開始")
        restart.setProperty("variant", "primary")
        restart.clicked.connect(lambda: self.done(100))
        close = qpushbutton("關閉")
        close.setProperty("variant", "ghost")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        row.addStretch()
        row.addWidget(restart)
        lay.addSpacing(lx(6))
        lay.addLayout(row)


class HelpOverlayWidget(qwidget):
    def __init__(self, parent: Optional[qwidget] = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(qt.FramelessWindowHint | qt.Tool)
        self.setAttribute(qt.WA_TranslucentBackground)
        self.setAttribute(qt.WA_ShowWithoutActivating)
        layout = qvboxlayout(self)
        layout.setContentsMargins(lx(20), px(20), px(20), px(20))
        card = qframe()
        card.setStyleSheet(f"QFrame {{ background: rgba(16,22,29,0.96); border: 1px solid {C_ACCENT}; border-radius: 14px; }}"
                           " QLabel { border: none; }")
        grid = qgridlayout(card)
        grid.setContentsMargins(lx(24), px(20), px(24), px(20))
        grid.setHorizontalSpacing(lx(18))
        title = qlabel("快捷鍵")
        title.setStyleSheet("font-size:16pt; font-weight:800; color:#e6edf3;")
        grid.addWidget(title, 0, 0, 1, 2)
        shortcuts = [
            ("W", "框正確 → 可以訓練"), ("E", "背景"), ("S", "要重標（清框重畫）"), ("Q", "待確認區"),
            ("A / ←", "上一張"), ("D / →", "下一張"), ("Ctrl + Z", "復原手動框"),
            ("X", "XML 框（顯示中按 W 會採用）"), ("Y", "YOLO 框（顯示中按 W 會採用）"),
            ("T", "XML 軌跡點"), ("R", "AVI 影片"),
            ("Ctrl + 滾輪", "縮放"), ("Ctrl + 拖曳", "平移"), ("F1 / ?", "這張說明"), ("F2", "使用教學"),
        ]
        for i, (key, desc) in enumerate(shortcuts, 1):
            k = qlabel(key)
            k.setStyleSheet("color:#ffd479; font-weight:700; font-family:'Cascadia Mono','Consolas';")
            grid.addWidget(k, i, 0)
            grid.addWidget(qlabel(desc), i, 1)
        hint = qlabel("按 Esc 或 F1 關閉")
        hint.setStyleSheet(f"color:{C_MUTED}; font-size:8pt;")
        grid.addWidget(hint, len(shortcuts) + 1, 0, 1, 2, alignment=qt.AlignCenter)
        layout.addWidget(card)

    def keyPressEvent(self, event) -> None:
        if event.key() in (qt.Key_Escape, qt.Key_F1) or (event.key() == qt.Key_Slash and not event.modifiers()):
            self.hide()
            return
        super().keyPressEvent(event)


class YoloPrelabelWorker(qthread):
    """YOLO 偵測到的框存到 01_YOLO預測，只當預框顯示；按 W 才會存成標籤。"""
    log_signal = signal(str)
    progress_signal = signal(int, int, int, int)
    finished_signal = signal(str, int, int, int)

    def __init__(self, image_dir, pred_dir, feature_root, model_path, confidence, skip_existing=True):
        super().__init__()
        self.image_dir = path(image_dir)
        self.pred_dir = path(pred_dir)
        self.feature_root = path(feature_root).resolve()
        self.model_path = path(model_path)
        self.confidence = float(confidence)
        self.skip_existing = bool(skip_existing)
        self.is_running = True

    def run(self) -> None:
        images = sorted(
            image for image in self.image_dir.rglob("*")
            if image.is_file()
            and image.name.lower().endswith("p.bmp")
            and not rs.is_relative_to(image.resolve(), self.feature_root)
            and not rs.is_tool_output_dir(image.parent.relative_to(self.image_dir))
        )
        if not images:
            self.log_signal.emit("⚠️ 找不到 *P.bmp 圖片。")
            self.finished_signal.emit("YOLO 預框選結束：沒有可處理的圖片", 0, 0, 0)
            return
        try:
            from ultralytics import YOLO
            model = YOLO(str(self.model_path))
        except Exception as exc:
            self.log_signal.emit(f"❌ 無法載入 YOLO 模型：{exc}")
            self.finished_signal.emit("YOLO 預框選失敗：請確認已安裝 ultralytics 並選取有效的模型權重", 0, 0, 1)
            return

        total = len(images)
        success = failed = skipped = 0
        self.log_signal.emit(f"開始 YOLO 預框選，共 {total} 張 *P.bmp 圖片。")
        for index, image_path in enumerate(images, 1):
            if not self.is_running:
                self.log_signal.emit("⚠️ 使用者中斷 YOLO 預框選。")
                break
            try:
                rel = image_path.parent.relative_to(self.image_dir)
                pred_path = self.pred_dir / rel / f"{image_path.stem}.txt"
                if self.skip_existing and pred_path.exists():
                    skipped += 1
                else:
                    rs.write_lines(pred_path, self._predict(model, image_path))
                    success += 1
            except Exception as exc:
                failed += 1
                self.log_signal.emit(f"❌ YOLO 預框選 {image_path.name} 失敗：{exc}")
            self.progress_signal.emit(index, total, success, failed)
            if index % 20 == 0 or index == total:
                self.log_signal.emit(f"[{index}/{total}] 新增 {success} 跳過 {skipped} 失敗 {failed}")
        status = "已中斷" if not self.is_running else "結束"
        self.finished_signal.emit(f"YOLO 預框選{status}：新增 {success}，跳過 {skipped}，失敗 {failed}", total, success, failed)

    def _predict(self, model, image_path: path) -> List[str]:
        frame = cv2.imdecode(np.fromfile(str(image_path), dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("無法讀取圖片")
        result = model.predict(source=frame, conf=self.confidence, verbose=False)[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None or not len(boxes):
            return []
        xywhn = boxes.xywhn.detach().cpu().numpy()
        classes = boxes.cls.detach().cpu().numpy()
        return [f"{int(c)} {x:.6f} {y:.6f} {w:.6f} {h:.6f}" for c, (x, y, w, h) in zip(classes, xywhn.tolist())]

    def stop(self) -> None:
        self.is_running = False


class LabelCanvas(qgraphicsview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = qgraphicsscene(self)
        self.setScene(self.scene)
        self.setTransformationAnchor(qgraphicsview.AnchorUnderMouse)
        self.setResizeAnchor(qgraphicsview.AnchorUnderMouse)
        self.setDragMode(qgraphicsview.NoDrag)
        self.setHorizontalScrollBarPolicy(qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(qt.ScrollBarAlwaysOff)
        self.setAlignment(qt.AlignCenter)
        self.setBackgroundBrush(qbrush(qcolor(18, 18, 24)))
        self.scene.setSceneRect(-2000, -2000, 4000, 4000)
        self.pixmap_item = None
        self.img_w = 1
        self.img_h = 1
        self.image_offset_x = 0.0
        self.image_offset_y = 0.0
        self.max_blank_ratio = 0.30
        self.original_box_items = []
        self.new_box_items = []
        self.new_boxes_coords = []
        self.trajectory_items = []
        self.reference_box_items: Dict[str, list] = {}
        self.on_boxes_changed = None
        self.drawing = False
        self.start_point = None
        self.current_rect_item = None
        self.readonly = False
        self.auto_fit = True  # 使用者縮放或平移前，視窗大小改變時自動貼齊

    def set_image(self, cv_img, reset_view=True, clear_boxes=True):
        self.img_h, self.img_w = cv_img.shape[:2]
        q_img = qimage(cv_img.data, self.img_w, self.img_h, 3 * self.img_w, qimage.Format_BGR888)
        pixmap = qpixmap.fromImage(q_img)
        if self.pixmap_item is None:
            self.pixmap_item = qgraphicspixmapitem(pixmap)
            self.pixmap_item.setZValue(-1)
            self.scene.addItem(self.pixmap_item)
        else:
            self.pixmap_item.setPixmap(pixmap)
        self.image_offset_x = -self.img_w / 2.0
        self.image_offset_y = -self.img_h / 2.0
        self.pixmap_item.setPos(self.image_offset_x, self.image_offset_y)
        self.scene.setSceneRect(-self.img_w, -self.img_h, self.img_w * 2.0, self.img_h * 2.0)
        if clear_boxes:
            self.clear_original_boxes()
            self.clear_new_boxes()
            self.clear_trajectory_points()
            self.clear_reference_boxes()
        if reset_view:
            self.auto_fit = True
        if self.auto_fit:
            self.resetTransform()
            self.fitInView(self.pixmap_item, qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.auto_fit and self.pixmap_item is not None:
            self.resetTransform()
            self.fitInView(self.pixmap_item, qt.KeepAspectRatio)

    def _clamp_scene_point(self, point):
        left = self.image_offset_x
        top = self.image_offset_y
        right = left + float(self.img_w)
        bottom = top + float(self.img_h)
        return min(max(left, point.x()), right), min(max(top, point.y()), bottom)

    def draw_label_boxes(self, yolo_lines):
        self.clear_original_boxes()
        pen = qpen(color_original, 1.2)
        font = qfont("Consolas", px(9), qfont.Bold)
        for i, line in enumerate(yolo_lines):
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            try:
                cls = int(parts[0])
                cx, cy, w, h = map(float, parts[1:5])
            except ValueError:
                continue
            x1 = (cx - w / 2) * self.img_w
            y1 = (cy - h / 2) * self.img_h
            pw = w * self.img_w
            ph = h * self.img_h
            sx1 = x1 + self.image_offset_x
            sy1 = y1 + self.image_offset_y
            ri = qgraphicsrectitem(sx1, sy1, pw, ph)
            ri.setPen(pen)
            ri.setBrush(qbrush(qcolor(0, 220, 100, 25)))
            self.scene.addItem(ri)
            self.original_box_items.append(ri)
            lbl = qgraphicstextitem(f"cls:{cls} #{i+1}")
            lbl.setFont(font)
            lbl.setDefaultTextColor(color_original)
            lbl.setPos(sx1, max(self.image_offset_y, sy1 - 16))
            self.scene.addItem(lbl)
            self.original_box_items.append(lbl)

    def draw_reference_boxes(self, group, yolo_lines, tag, color):
        """預框（XML / YOLO）：虛線，只供參考；顯示中時按 W 才會被採用。"""
        self.clear_reference_boxes(group)
        pen = qpen(color, 1.4, qt.DashLine)
        font = qfont("Consolas", px(8), qfont.Bold)
        items = self.reference_box_items.setdefault(group, [])
        for i, (cx, cy, w, h) in enumerate(rs.parse_yolo_boxes(yolo_lines)):
            x1 = (cx - w / 2) * self.img_w + self.image_offset_x
            y1 = (cy - h / 2) * self.img_h + self.image_offset_y
            ri = qgraphicsrectitem(x1, y1, w * self.img_w, h * self.img_h)
            ri.setPen(pen)
            self.scene.addItem(ri)
            ti = qgraphicstextitem(f"{tag} #{i + 1}")
            ti.setFont(font)
            ti.setDefaultTextColor(color)
            ti.setPos(x1, y1 + h * self.img_h)
            self.scene.addItem(ti)
            items += [ri, ti]

    def clear_reference_boxes(self, group=None):
        for g in ([group] if group else list(self.reference_box_items)):
            for item in self.reference_box_items.get(g, []):
                if item.scene():
                    self.scene.removeItem(item)
            self.reference_box_items[g] = []

    def clear_original_boxes(self):
        for item in self.original_box_items:
            if item.scene():
                self.scene.removeItem(item)
        self.original_box_items.clear()

    def clear_new_boxes(self):
        for ri, ti in self.new_box_items:
            if ri.scene():
                self.scene.removeItem(ri)
            if ti.scene():
                self.scene.removeItem(ti)
        self.new_box_items.clear()
        self.new_boxes_coords.clear()

    def clear_trajectory_points(self):
        for item in self.trajectory_items:
            if item.scene():
                self.scene.removeItem(item)
        self.trajectory_items.clear()

    def draw_trajectory_points(self, points):
        self.clear_trajectory_points()
        if not points:
            return
        step = max(1, (len(points) + 1999) // 2000)
        pts = points[::step]
        if len(pts) < 2:
            pts = points
        lpen = qpen(qcolor(255, 193, 7, 180), 1.2)
        ppen = qpen(qcolor(255, 213, 79, 220), 0.8)
        pbr  = qbrush(qcolor(255, 193, 7, 190))
        r = 1.6
        for idx, (x, y) in enumerate(pts):
            px = min(max(0.0, x), float(self.img_w)) + self.image_offset_x
            py = min(max(0.0, y), float(self.img_h)) + self.image_offset_y
            ei = qgraphicsellipseitem(px - r, py - r, r * 2, r * 2)
            ei.setPen(ppen)
            ei.setBrush(pbr)
            self.scene.addItem(ei)
            self.trajectory_items.append(ei)
            if idx > 0:
                px0 = min(max(0.0, pts[idx-1][0]), float(self.img_w)) + self.image_offset_x
                py0 = min(max(0.0, pts[idx-1][1]), float(self.img_h)) + self.image_offset_y
                li = qgraphicslineitem(px0, py0, px, py)
                li.setPen(lpen)
                self.scene.addItem(li)
                self.trajectory_items.append(li)

    def undo_last_new_box(self):
        if not self.new_box_items:
            return False
        ri, ti = self.new_box_items.pop()
        if ri.scene():
            self.scene.removeItem(ri)
        if ti.scene():
            self.scene.removeItem(ti)
        if self.new_boxes_coords:
            self.new_boxes_coords.pop()
        return True

    def zoom_in(self):
        self.auto_fit = False
        self.scale(1.15, 1.15)
        self._clamp_view_center()

    def zoom_out(self):
        self.auto_fit = False
        self.scale(1 / 1.15, 1 / 1.15)
        self._clamp_view_center()

    def reset_zoom(self):
        self.auto_fit = False
        self.resetTransform()
        if self.pixmap_item:
            self.centerOn(self.image_offset_x + self.img_w / 2, self.image_offset_y + self.img_h / 2)
        self._clamp_view_center()

    def fit_to_image(self):
        self.auto_fit = True
        if self.pixmap_item is None:
            return
        self.resetTransform()
        self.fitInView(self.pixmap_item, qt.KeepAspectRatio)
        self._clamp_view_center()

    def _clamp_view_center(self):
        if not self.pixmap_item:
            return
        vr = self.mapToScene(self.viewport().rect()).boundingRect()
        vis_w = max(1e-6, vr.width())
        vis_h = max(1e-6, vr.height())
        il = self.image_offset_x
        ir = il + float(self.img_w)
        it = self.image_offset_y
        ib = it + float(self.img_h)
        mb_x = vis_w * self.max_blank_ratio
        mb_y = vis_h * self.max_blank_ratio
        min_cx = il - mb_x + vis_w / 2
        max_cx = ir + mb_x - vis_w / 2
        min_cy = it - mb_y + vis_h / 2
        max_cy = ib + mb_y - vis_h / 2
        cur_cx = vr.center().x()
        cur_cy = vr.center().y()
        img_cx = il + self.img_w / 2
        img_cy = it + self.img_h / 2
        if min_cx > max_cx:
            tcx = img_cx
        else:
            tcx = min(max(cur_cx, min_cx), max_cx)
        if min_cy > max_cy:
            tcy = img_cy
        else:
            tcy = min(max(cur_cy, min_cy), max_cy)
        if abs(tcx - cur_cx) > 1e-4 or abs(tcy - cur_cy) > 1e-4:
            self.centerOn(tcx, tcy)

    def mousePressEvent(self, event):
        if event.modifiers() & qt.ControlModifier and event.button() == qt.LeftButton:
            self.auto_fit = False
            self.setDragMode(qgraphicsview.ScrollHandDrag)
            super().mousePressEvent(event)
            return
        if not self.readonly and event.button() == qt.LeftButton and self.pixmap_item:
            self.drawing = True
            sx, sy = self._clamp_scene_point(self.mapToScene(event.pos()))
            self.start_point = (sx, sy)
            self.current_rect_item = qgraphicsrectitem()
            self.current_rect_item.setPen(qpen(color_new_box, 1.5, qt.DashLine))
            self.scene.addItem(self.current_rect_item)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragMode() == qgraphicsview.ScrollHandDrag:
            super().mouseMoveEvent(event)
            self._clamp_view_center()
            return
        if self.drawing and self.current_rect_item:
            px, py = self._clamp_scene_point(self.mapToScene(event.pos()))
            sx, sy = self.start_point
            self.current_rect_item.setRect(min(sx, px), min(sy, py), abs(sx - px), abs(sy - py))
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragMode() == qgraphicsview.ScrollHandDrag:
            self.setDragMode(qgraphicsview.NoDrag)
            super().mouseReleaseEvent(event)
            self._clamp_view_center()
            return
        if event.button() == qt.LeftButton and self.drawing:
            self.drawing = False
            r = self.current_rect_item.rect().normalized()
            x1, y1 = self._clamp_scene_point(r.topLeft())
            x2, y2 = self._clamp_scene_point(r.bottomRight())
            w = max(0.0, x2 - x1)
            h = max(0.0, y2 - y1)
            self.current_rect_item.setRect(x1, y1, w, h)
            if w > 4 and h > 4:
                self.current_rect_item.setPen(qpen(color_new_box, 1.5))
                self.current_rect_item.setBrush(qbrush(qcolor(255, 80, 80, 30)))
                self.new_boxes_coords.append([x1 - self.image_offset_x, y1 - self.image_offset_y,
                                              x2 - self.image_offset_x, y2 - self.image_offset_y])
                ti = qgraphicstextitem(f"NEW #{len(self.new_boxes_coords)}")
                ti.setFont(qfont("Consolas", px(9), qfont.Bold))
                ti.setDefaultTextColor(color_new_box)
                ti.setPos(x1, max(self.image_offset_y, y1 - 16))
                self.scene.addItem(ti)
                self.new_box_items.append((self.current_rect_item, ti))
                if self.on_boxes_changed:
                    self.on_boxes_changed()
            else:
                self.scene.removeItem(self.current_rect_item)
            self.current_rect_item = None
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & qt.ControlModifier:
            self.auto_fit = False
            factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
            self._clamp_view_center()
            event.accept()
            return
        super().wheelEvent(event)

class _NoScrollSlider(qslider):
    """滾輪事件不傳給 Slider，直接往上層傳。"""
    def wheelEvent(self, event):
        event.ignore()

class _SidebarWheelGuard(qobject):
    """側欄裡的滑桿、下拉選單、數字框不吃滾輪；滾輪一律拿來捲動側欄，避免捲動時誤改設定。"""

    def __init__(self, scroll_area):
        super().__init__(scroll_area)
        self.scroll_area = scroll_area

    def eventFilter(self, obj, event):
        if event.type() == qevent.Wheel:
            qapplication.sendEvent(self.scroll_area.verticalScrollBar(), event)
            return True
        return False


class _NoScrollButton(qpushbutton):
    """滾輪事件不傳給按鈕，直接往上層傳，避免誤觸。"""
    def wheelEvent(self, event):
        event.ignore()

class CollapsibleSection(qframe):
    """側欄的一個功能區：置中的標題列可點擊收合，內容掛在標題下面。"""

    def __init__(self, title: str, expanded: bool = True):
        super().__init__()
        self.setObjectName("section")
        self._title = title
        v = qvboxlayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(lx(0))
        self.header = qpushbutton()
        self.header.setObjectName("sectionHeader")
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setFocusPolicy(qt.NoFocus)
        self.header.setCursor(qt.PointingHandCursor)
        self.body = qwidget()
        self.body.setObjectName("sectionBody")
        self.body_layout = qvboxlayout(self.body)
        self.body_layout.setContentsMargins(lx(14), px(12), px(14), px(14))
        self.body_layout.setSpacing(lx(10))
        v.addWidget(self.header)
        v.addWidget(self.body)
        self.header.toggled.connect(self._sync)
        self._sync(expanded)

    def _sync(self, expanded: bool) -> None:
        self.body.setVisible(expanded)
        self.header.setText(f"{self._title}   {'▼' if expanded else '▶'}")


ORDER_OPTIONS = ["依檔名", "爭議優先（YOLO、XML 不一致的先看）", "還沒審查的先看"]


class UnifiedPipelineWidget(qwidget):
    def __init__(self):
        super().__init__()
        self.xml_dir = ""
        self.image_dir = ""
        self.output_root = ""
        self.feature_root: Optional[path] = None
        self.report_dir: Optional[path] = None
        self.converted_label_dir: Optional[path] = None
        self.yolo_pred_dir: Optional[path] = None
        self.staging_root: Optional[path] = None
        self.router: Optional[rs.StagingRouter] = None

        self.yolo_worker: Optional[YoloPrelabelWorker] = None
        self.image_items: List[Dict] = []
        self.current_index = 0
        self.current_yolo_lines: List[str] = []
        self.xml_prebox_lines: List[str] = []
        self.yolo_prebox_lines: List[str] = []
        self.prebox_suppressed = False   # 按 S 後這張圖不再採用預框
        self.avi_dir = ""
        self.current_trajectory_points: List[Tuple[float, float]] = []
        self.decisions: Dict[str, Dict] = {}

        self._session_decisions_path: Optional[path] = None
        self._latest_decisions_path: Optional[path] = None
        self._session_decisions_written = 0
        self._session_start_time: Optional[datetime.datetime] = None
        self._decision_timestamps: List[datetime.datetime] = []

        # --- 影片播放狀態 ---
        self.avi_index: Dict[str, str] = {}
        self.cap: Optional[cv2.VideoCapture] = None
        self.video_timer = qtimer(self)
        self.video_timer.timeout.connect(self._update_video_frame)
        self.is_playing = False
        self.user_is_scrubbing = False

        self.setup_ui()

    # ── UI ──────────────────────────────────────────────────────
    def _btn(self, text: str, variant: str = "", tip: str = "") -> "_NoScrollButton":
        b = _NoScrollButton(text)
        if variant:
            b.setProperty("variant", variant)
        if tip:
            b.setToolTip(tip)
        b.setFocusPolicy(qt.NoFocus)  # 讓 W/E/S/Q 等快捷鍵永遠送到主視窗
        return b

    def _lbl(self, text: str, muted: bool = False) -> qlabel:
        lbl = qlabel(text)
        lbl.setWordWrap(True)
        if muted:
            lbl.setProperty("muted", "true")
        return lbl

    def _section(self, title: str, parent_layout: qvboxlayout, expanded: bool = True) -> qvboxlayout:
        sec = CollapsibleSection(title, expanded)
        self.sections[title] = sec
        parent_layout.addWidget(sec)
        return sec.body_layout

    def _sub_title(self, text: str) -> qlabel:
        lbl = qlabel(text)
        lbl.setAlignment(qt.AlignCenter)
        lbl.setStyleSheet(f"color:{C_MUTED}; font-size:8pt; font-weight:700; letter-spacing:2px;"
                          f" border-bottom:1px solid {C_BORDER}; padding-bottom:3px;")
        return lbl

    def _hint(self, text: str) -> qlabel:
        lbl = qlabel(text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"color:{C_MUTED}; font-size:8.5pt;")
        return lbl

    def _path_lbl(self) -> qlabel:
        lbl = self._lbl("—", muted=True)
        lbl.setWordWrap(False)
        return lbl

    def _set_path(self, lbl: qlabel, p: str) -> None:
        lbl.setText(path(p).name or p)
        lbl.setToolTip(p)

    @staticmethod
    def _form() -> qformlayout:
        f = qformlayout()
        f.setVerticalSpacing(lx(8))
        f.setHorizontalSpacing(lx(10))
        f.setFieldGrowthPolicy(qformlayout.AllNonFixedFieldsGrow)
        f.setLabelAlignment(qt.AlignLeft | qt.AlignVCenter)
        return f

    def _switch(self, tip: str) -> qcheckbox:
        c = qcheckbox()
        c.setObjectName("switch")
        c.setToolTip(tip)
        c.setFocusPolicy(qt.NoFocus)
        c.setCursor(qt.PointingHandCursor)
        return c

    def _switch_row(self, title: str, switch: qcheckbox) -> qwidget:
        row = qwidget()
        row.setObjectName("switchRow")
        lay = qhboxlayout(row)
        lay.setContentsMargins(0, lx(6), 0, lx(2))
        lbl = qlabel(title)
        lbl.setStyleSheet("font-size:10pt; font-weight:700; color:#e6edf3;")
        lay.addWidget(lbl)
        lay.addStretch()
        state = qlabel()
        state.setStyleSheet(f"color:{C_MUTED};")
        switch.toggled.connect(lambda on: state.setText("開" if on else "關"))
        lay.addWidget(state)
        lay.addWidget(switch)
        return row

    def _toggle(self, text: str, tip: str) -> qcheckbox:
        c = qcheckbox(text)
        c.setToolTip(tip)
        c.setFocusPolicy(qt.NoFocus)
        return c

    def setup_ui(self) -> None:
        root_layout = qhboxlayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        splitter = qsplitter(qt.Horizontal)

        # ── 左側欄 ──
        self.sections: Dict[str, CollapsibleSection] = {}
        left_scroll = qscrollarea()
        self.left_scroll = left_scroll
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(qt.ScrollBarAlwaysOff)
        left_scroll.setFixedWidth(lx(330))
        left_widget = qwidget()
        left_widget.setObjectName("sidebar")
        left = qvboxlayout(left_widget)
        left.setContentsMargins(lx(14), px(14), px(10), px(14))
        left.setSpacing(lx(12))

        head_row = qhboxlayout()
        title = qlabel("☄️ B316 流星標註")
        title.setStyleSheet("font-size:15pt; font-weight:800; color:#e6edf3; letter-spacing:1px;")
        btn_guide = self._btn("📖 教學", "soft", tip="使用教學 (F2)")
        btn_guide.setFixedHeight(px(32))
        btn_guide.clicked.connect(lambda: self.window()._show_guide())
        self.btn_guide = btn_guide
        head_row.addWidget(title, 1)
        head_row.addWidget(btn_guide)
        left.addLayout(head_row)

        # 1 來源
        sec = self._section("1 · 來源", left)
        sec.addWidget(self._hint("選一個大資料夾，裡面要有 XML、Images、AVI 三個子資料夾（AVI 可以沒有）。"))
        root_row = qhboxlayout()
        self.btn_source_root = self._btn("📂 選擇資料夾", "primary", tip="選放資料的大資料夾，例如「範例資料」")
        self.btn_source_root.setMinimumWidth(px(120))
        self.lbl_source_root = self._path_lbl()
        root_row.addWidget(self.btn_source_root)
        root_row.addWidget(self.lbl_source_root, 1)
        sec.addLayout(root_row)
        sec.addWidget(self._sub_title("找到的子資料夾（也可以分別指定）"))
        grid = qgridlayout()
        grid.setHorizontalSpacing(lx(10))
        grid.setVerticalSpacing(lx(8))
        self.btn_xml_dir = self._btn("📄 XML", tip="放 XML 檔的資料夾")
        self.btn_image_dir = self._btn("🖼️ 圖片", tip="放 *P.bmp 圖片的資料夾")
        self.btn_load_avi_dir = self._btn("🎬 影片", tip="放原始 AVI 影片的資料夾")
        self.btn_output_root = self._btn("📁 輸出", tip="標籤、分類好的圖片、紀錄都存在這裡")
        self.lbl_xml_dir = self._path_lbl()
        self.lbl_image_dir = self._path_lbl()
        self.lbl_avi_status = self._path_lbl()
        self.lbl_output_root = self._path_lbl()
        for r, (b, l) in enumerate([(self.btn_xml_dir, self.lbl_xml_dir), (self.btn_image_dir, self.lbl_image_dir),
                                    (self.btn_load_avi_dir, self.lbl_avi_status), (self.btn_output_root, self.lbl_output_root)]):
            b.setMinimumWidth(px(76))
            grid.addWidget(b, r, 0)
            grid.addWidget(l, r, 1)
        sec.addLayout(grid)
        form = self._form()
        self.edit_annotator = qlineedit(str(load_settings().get("annotator", "human")))
        self.edit_annotator.setToolTip("你的名字或代號，會寫進審查紀錄")
        self.combo_shower = qcombobox()
        self.combo_shower.addItems(["General (未指定)", "GEM", "PER", "SPO"])
        self.combo_shower.setToolTip("這批資料屬於哪個流星群；每個流星群的標籤和紀錄分開存")
        form.addRow("標註者", self.edit_annotator)
        form.addRow("流星群", self.combo_shower)
        sec.addLayout(form)

        # 2 預框選
        sec = self._section("2 · 預框選", left)
        sec.addWidget(self._hint("XML 和 YOLO 的框都只是輔助，不一定準。兩個開關一次只能開一個，"
                                 "開著的那種框會畫在圖上，按 W 就存成標籤；都關掉就自己畫。"))
        self.sw_xml = self._switch("顯示並採用 XML 框（快捷鍵 X）")
        sec.addWidget(self._switch_row("🟨 XML 框", self.sw_xml))
        form = self._form()
        self.spin_class = qspinbox()
        self.spin_class.setRange(0, 99)
        self.spin_class.setToolTip("YOLO 標籤裡的類別編號，流星通常是 0")
        pad_row = qhboxlayout()
        self.slider_padding_scale = _NoScrollSlider(qt.Horizontal)
        self.slider_padding_scale.setRange(20, 120)
        self.slider_padding_scale.setValue(55)
        self.slider_padding_scale.setToolTip("框比軌跡多留多少邊；往右框越大")
        self.lbl_padding_scale = qlabel("0.55x")
        self.lbl_padding_scale.setFixedWidth(px(44))
        self.btn_suggest_padding = self._btn("📐 建議", tip="依你重畫過的框，算出最貼近的邊距（需要 3 張以上）")
        pad_row.addWidget(self.slider_padding_scale, 1)
        pad_row.addWidget(self.lbl_padding_scale)
        pad_row.addWidget(self.btn_suggest_padding)
        form.addRow("類別編號", self.spin_class)
        form.addRow("框的邊距", pad_row)
        sec.addLayout(form)
        sec.addWidget(self._hint("選好 XML 和圖片就會自動畫出來，不用另外轉換。"))

        self.sw_yolo = self._switch("顯示並採用 YOLO 框（快捷鍵 Y）")
        sec.addWidget(self._switch_row("🟦 YOLO 框", self.sw_yolo))
        form = self._form()
        yolo_model_row = qhboxlayout()
        self.edit_yolo_model = qlineedit()
        self.edit_yolo_model.setReadOnly(True)
        self.edit_yolo_model.setPlaceholderText("還沒選 .pt 權重")
        self.btn_choose_yolo_model = self._btn("選擇", tip="選擇 YOLO 權重檔（.pt）")
        yolo_model_row.addWidget(self.edit_yolo_model, 1)
        yolo_model_row.addWidget(self.btn_choose_yolo_model)
        self.spin_yolo_confidence = qspinbox()
        self.spin_yolo_confidence.setRange(1, 99)
        self.spin_yolo_confidence.setValue(25)
        self.spin_yolo_confidence.setSuffix(" %")
        self.spin_yolo_confidence.setToolTip("低於這個信心的框不要；漏框多就調低，誤框多就調高")
        form.addRow("模型權重", yolo_model_row)
        form.addRow("信心門檻", self.spin_yolo_confidence)
        sec.addLayout(form)
        self.chk_yolo_skip_existing = self._toggle("預測過的圖不再重跑", "換了新模型想全部重跑時，取消勾選")
        self.chk_yolo_skip_existing.setChecked(True)
        sec.addWidget(self.chk_yolo_skip_existing)
        yolo_btns = qhboxlayout()
        self.btn_yolo_prelabel = self._btn("▶ YOLO 預框選全部圖片", "primary")
        self.btn_yolo_stop = self._btn("■ 停止", "danger")
        self.btn_yolo_stop.setEnabled(False)
        self.btn_yolo_stop.hide()
        yolo_btns.addWidget(self.btn_yolo_prelabel, 1)
        yolo_btns.addWidget(self.btn_yolo_stop)
        sec.addLayout(yolo_btns)

        self.progress_convert = qprogressbar()
        self.progress_convert.setFixedHeight(lx(6))
        self.progress_convert.hide()
        self.lbl_yolo_status = self._lbl("", muted=True)
        self.lbl_yolo_status.setAlignment(qt.AlignCenter)
        sec.addWidget(self.progress_convert)
        sec.addWidget(self.lbl_yolo_status)

        settings = load_settings()
        default_model = APP_DIR / "models" / "meteor_prelabel.pt"
        model = settings.get("yolo_model") or (str(default_model) if default_model.is_file() else "")
        if model and path(model).is_file():
            self.edit_yolo_model.setText(model)

        # 3 審查
        sec = self._section("3 · 審查", left)
        form = self._form()
        self.combo_order = qcombobox()
        self.combo_order.addItems(ORDER_OPTIONS)
        form.addRow("審查順序", self.combo_order)
        sec.addLayout(form)
        sec.addWidget(self._hint("跑過 YOLO 後選「爭議優先」，XML 和 YOLO 不一樣的圖會先出現。"))
        self.progress_review = qprogressbar()
        self.progress_review.setObjectName("reviewBar")
        self.progress_review.setFixedHeight(lx(22))
        self.progress_review.setFormat("已審查 %v / %m 張")
        self.progress_review.setRange(0, 1)
        self.progress_review.setValue(0)
        sec.addWidget(self.progress_review)
        self.lbl_eta = self._lbl("", muted=True)
        self.lbl_eta.setAlignment(qt.AlignRight | qt.AlignVCenter)
        sec.addWidget(self.lbl_eta)
        chips = qgridlayout()
        chips.setSpacing(lx(6))
        self.bucket_chips: Dict[str, qlabel] = {}
        for i, key in enumerate(["ready", "negative", "needs_rebox", "undefined", "pending"]):
            chip = qlabel()
            chip.setAlignment(qt.AlignCenter)
            chip.setFixedHeight(px(26))
            self.bucket_chips[key] = chip
            chips.addWidget(chip, i // 3, i % 3)
        sec.addLayout(chips)
        sec.addWidget(self._hint("每個顏色對應一個資料夾，按 W／E／S／Q 後圖片會自動放進去。"))
        self.lbl_usable_rate = self._lbl("", muted=True)
        self.lbl_usable_rate.setAlignment(qt.AlignCenter)
        sec.addWidget(self.lbl_usable_rate)

        # 4 影像
        sec = self._section("4 · 影像", left, expanded=False)
        sec.addWidget(self._hint("看不清楚就按「調亮」，影片也一起變。右邊的齒輪可以設定兩個按鈕各自的數值。只影響畫面，不改原圖。"))
        lay_enh = self._form()
        self.slider_bright = _NoScrollSlider(qt.Horizontal)
        self.slider_contrast = _NoScrollSlider(qt.Horizontal)
        self.slider_gamma = _NoScrollSlider(qt.Horizontal)
        self.slider_bright.setRange(*BRIGHT_RANGE)
        self.slider_contrast.setRange(*CONTRAST_RANGE)
        self.slider_gamma.setRange(*GAMMA_RANGE)
        self.slider_gamma.setValue(100)
        self.presets = load_presets()
        lay_enh.addRow("亮度", self.slider_bright)
        lay_enh.addRow("對比", self.slider_contrast)
        lay_enh.addRow("暗部提亮", self.slider_gamma)
        sec.addLayout(lay_enh)
        presets = qhboxlayout()
        self.btn_preset_weak = self._btn("稍微調亮")
        self.btn_preset_reset = self._btn("原圖")
        self.btn_preset_strong = self._btn("大幅調亮")
        for b in (self.btn_preset_weak, self.btn_preset_reset, self.btn_preset_strong):
            b.setCheckable(True)
            b.setToolTip("套用你在齒輪設定的數值" if b is not self.btn_preset_reset else "回到原圖")
            presets.addWidget(b)
        self.btn_preset_reset.setChecked(True)
        self.btn_enhance_cfg = self._btn("⚙", "ghost", tip="設定「稍微調亮」「大幅調亮」各自的三個數值")
        self.btn_enhance_cfg.setFixedWidth(px(40))
        self.btn_enhance_cfg.clicked.connect(self.open_enhance_settings)
        presets.addWidget(self.btn_enhance_cfg)
        sec.addLayout(presets)

        # 5 輸出
        sec = self._section("5 · 輸出", left, expanded=False)
        sec.addWidget(self._hint("把標好的圖片和標籤檔輸出成訓練用的資料夾。"
                                 "可以依比例隨機切出一部分當驗證集，也可以不切，全部當訓練集。"))
        self.chk_split_val = self._toggle("切出驗證集", "取消勾選＝全部圖片都當訓練集")
        self.chk_split_val.setChecked(True)
        sec.addWidget(self.chk_split_val)
        val_row = qhboxlayout()
        self.slider_val_ratio = _NoScrollSlider(qt.Horizontal)
        self.slider_val_ratio.setRange(5, 50)
        self.slider_val_ratio.setSingleStep(5)
        self.slider_val_ratio.setPageStep(5)
        self.slider_val_ratio.setValue(10)
        self.slider_val_ratio.setToolTip("拖曳調整驗證集比例，一般 10%～20%")
        self.lbl_val_ratio = qlabel()
        self.lbl_val_ratio.setFixedWidth(px(130))
        self.lbl_val_ratio.setAlignment(qt.AlignRight | qt.AlignVCenter)
        val_row.addWidget(self.slider_val_ratio, 1)
        val_row.addWidget(self.lbl_val_ratio)
        sec.addLayout(val_row)
        self.chk_pack_unreviewed = self._toggle("也輸出還沒審查的圖", "還沒按 W／E 的圖也一起輸出（不建議）")
        self.chk_hardlink = self._toggle("分類時不複製圖片（省空間）",
                                         "分類資料夾裡的圖片只建捷徑，不複製一份；跨硬碟時會自動改回複製")
        sec.addWidget(self.chk_pack_unreviewed)
        sec.addWidget(self.chk_hardlink)
        self.btn_submit_dataset = self._btn("📦 打包資料集", "primary")
        sec.addWidget(self.btn_submit_dataset)
        sec.addWidget(self._hint("只輸出標成「可以訓練」和「背景」的圖；「要重標」和「待確認」不會輸出。"))

        # 紀錄
        sec = self._section("紀錄", left, expanded=False)
        self.txt_log = qtextedit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setFixedHeight(lx(160))
        sec.addWidget(self.txt_log)
        left.addStretch()
        left_scroll.setWidget(left_widget)
        self._wheel_guard = _SidebarWheelGuard(left_scroll)
        for w in left_widget.findChildren(qwidget):
            if isinstance(w, (qabstractslider, qcombobox, qabstractspinbox)):
                w.installEventFilter(self._wheel_guard)

        # ── 右側：標頭 + 畫布 + 操作列 ──
        right = qwidget()
        rl = qvboxlayout(right)
        rl.setContentsMargins(lx(10), px(12), px(12), px(12))
        rl.setSpacing(lx(8))

        header = qframe()
        header.setObjectName("headerBar")
        hl = qvboxlayout(header)
        hl.setContentsMargins(lx(12), px(8), px(12), px(8))
        name_col = qhboxlayout()
        self.lbl_filename = qlabel("還沒載入圖片")
        self.lbl_filename.setStyleSheet("font-size:11pt; font-weight:700; color:#e6edf3;")
        self.lbl_sampling_group = self._lbl("—", muted=True)
        self.lbl_sampling_group.setStyleSheet("font-size:8pt;")
        name_col.addWidget(self.lbl_filename)
        name_col.addWidget(self.lbl_sampling_group, 1)
        hl.addLayout(name_col)
        chip_row = qhboxlayout()
        self.chip_decision = qlabel("未審查")
        self.chip_agreement = qlabel("尚無 YOLO 預測")
        self.chip_label = qlabel("按 W 存 0 個框")
        for c in (self.chip_decision, self.chip_agreement, self.chip_label):
            chip_row.addWidget(c)
        chip_row.addStretch()
        hl.addLayout(chip_row)
        rl.addWidget(header)

        self.toolbar = qwidget()
        tools = qhboxlayout(self.toolbar)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(lx(6))
        self.btn_zoom_out = self._btn("－ 縮小", tip="也可以按住 Ctrl 滾滑鼠滾輪")
        self.btn_zoom_in = self._btn("＋ 放大", tip="也可以按住 Ctrl 滾滑鼠滾輪")
        self.btn_zoom_fit = self._btn("↔ 符合視窗", tip="整張圖剛好放進畫面")
        self.btn_zoom_reset = self._btn("1:1 原尺寸", tip="一個像素對一個像素")
        for b in (self.btn_zoom_out, self.btn_zoom_in, self.btn_zoom_fit, self.btn_zoom_reset):
            b.setMinimumWidth(px(40))
            tools.addWidget(b)
        self.btn_undo = self._btn("← 復原框", tip="復原最後一個手動畫的框（Ctrl+Z）")
        tools.addWidget(self.btn_undo)
        tools.addSpacing(lx(14))
        st = load_settings()
        self.chk_show_xml_box = self._toggle("XML 框  X", "XML 軌跡算出的框（黃色虛線）；顯示中按 W 會採用")
        self.chk_show_xml_box.setChecked(bool(st.get("show_xml_box", True)))
        self.chk_show_yolo = self._toggle("YOLO 框  Y", "YOLO 偵測到的框（藍色虛線）；顯示中按 W 會採用")
        # XML 框和 YOLO 框互斥：同一時間最多開一種
        self.chk_show_yolo.setChecked(bool(st.get("show_yolo_box", False)) and not self.chk_show_xml_box.isChecked())
        self.chk_show_xml_traj = self._toggle("軌跡  T", "XML 軌跡點（只供參考，不會存）")
        self.chk_show_xml_traj.setChecked(True)
        self.chk_show_avi = self._toggle("影片  R", "AVI 影片（XML 無軌跡時會強制開啟）")
        self.chk_show_avi.setChecked(True)
        for c in (self.chk_show_xml_box, self.chk_show_yolo, self.chk_show_xml_traj, self.chk_show_avi):
            tools.addWidget(c)
        tools.addStretch()
        rl.addWidget(self.toolbar)

        self.lbl_xml_empty_warning = qlabel("⚠️  XML 沒有軌跡：看影片，沒有流星就按 E")
        self.lbl_xml_empty_warning.setStyleSheet(
            "background:#3a1618; color:#ffaba8; font-weight:700; padding:6px 12px;"
            " border:1px solid #6e2a2e; border-radius:8px;")
        self.lbl_xml_empty_warning.setAlignment(qt.AlignCenter)
        self.lbl_xml_empty_warning.hide()
        rl.addWidget(self.lbl_xml_empty_warning)

        # 圖片與影片左右並排、預設一樣大
        self.splitter_display = qsplitter(qt.Horizontal)
        self.splitter_display.setChildrenCollapsible(False)
        self.canvas = LabelCanvas()
        self.canvas.setToolTip("左鍵拖曳畫框 · Ctrl+滾輪縮放 · Ctrl+拖曳平移")
        self.canvas.on_boxes_changed = lambda: self._update_label_chip()
        self.canvas.setStyleSheet(f"border:1px solid {C_BORDER}; border-radius:10px;")
        self.grp_video = qframe()
        self.grp_video.setObjectName("videoPane")
        lay_video = qvboxlayout(self.grp_video)
        lay_video.setContentsMargins(lx(8), px(8), px(8), px(8))
        self.canvas_vid = LabelCanvas()
        self.canvas_vid.readonly = True
        self.canvas_vid.setStyleSheet("border:none;")
        vid_ctrl = qhboxlayout()
        self.btn_vid_play = self._btn("▶", tip="播放／暫停")
        self.btn_vid_play.setMinimumWidth(px(40))
        self.slider_vid_progress = _NoScrollSlider(qt.Horizontal)
        self.slider_vid_progress.setEnabled(False)
        self.lbl_vid_frame = self._lbl("0 / 0", muted=True)
        self.lbl_vid_frame.setWordWrap(False)
        self.lbl_vid_frame.setFixedWidth(px(70))
        self.lbl_vid_frame.setAlignment(qt.AlignRight | qt.AlignVCenter)
        vid_ctrl.addWidget(self.btn_vid_play)
        vid_ctrl.addWidget(self.slider_vid_progress, 1)
        vid_ctrl.addWidget(self.lbl_vid_frame)
        lay_video.addWidget(self.canvas_vid, 1)
        lay_video.addLayout(vid_ctrl)
        self.splitter_display.addWidget(self.canvas)
        self.splitter_display.addWidget(self.grp_video)
        self.splitter_display.setStretchFactor(0, 1)
        self.splitter_display.setStretchFactor(1, 1)
        self.splitter_display.setSizes([1000, 1000])
        rl.addWidget(self.splitter_display, 1)

        action = qframe()
        self.action_bar = action
        action.setObjectName("actionBar")
        al = qhboxlayout(action)
        al.setContentsMargins(lx(10), px(8), px(10), px(8))
        al.setSpacing(lx(8))
        self.btn_prev = self._btn("◀  A", tip="上一張")
        self.btn_next = self._btn("D  ▶", tip="下一張")
        self.btn_mark_usable = self._decision_btn("W", "可以訓練", "ready")
        self.btn_mark_negative = self._decision_btn("E", "背景", "negative")
        self.btn_mark_needs = self._decision_btn("S", "要重標", "needs_rebox")
        self.btn_mark_unknown = self._decision_btn("Q", "待確認", "undefined")
        self.btn_mark_usable.setToolTip("存下畫面上的框 → 可以訓練（自己畫的＋顯示中的 XML／YOLO 框）")
        self.btn_mark_negative.setToolTip("沒有流星 → 背景")
        self.btn_mark_needs.setToolTip("框不對 → 放進要重標並隱藏預框，拖出新框後按 W")
        self.btn_mark_unknown.setToolTip("看不出來 → 待確認區，不會被打包")
        al.addWidget(self.btn_prev)
        al.addWidget(self.btn_next)
        al.addStretch()
        for b in (self.btn_mark_usable, self.btn_mark_negative, self.btn_mark_needs, self.btn_mark_unknown):
            al.addWidget(b)
        rl.addWidget(action)

        splitter.addWidget(left_scroll)
        splitter.addWidget(right)
        splitter.setSizes([420, 1160])
        root_layout.addWidget(splitter)

        # ── 訊號 ──
        self.btn_source_root.clicked.connect(self.select_source_root)
        self.btn_xml_dir.clicked.connect(self.select_xml_dir)
        self.btn_image_dir.clicked.connect(self.select_image_dir)
        self.btn_output_root.clicked.connect(self.select_output_root)
        self.btn_load_avi_dir.clicked.connect(self.select_avi_dir)
        self.btn_choose_yolo_model.clicked.connect(self.choose_yolo_model)
        self.btn_yolo_prelabel.clicked.connect(self.start_yolo_prelabel)
        self.btn_yolo_stop.clicked.connect(self.stop_yolo_prelabel)
        self.btn_submit_dataset.clicked.connect(lambda: self.pack_dataset())
        self.btn_suggest_padding.clicked.connect(self.suggest_padding)
        self.chk_hardlink.toggled.connect(self._on_hardlink_toggled)
        self.chk_split_val.toggled.connect(lambda _c: self._update_val_ratio_label())
        self.slider_val_ratio.valueChanged.connect(lambda _v: self._update_val_ratio_label())
        self.combo_order.currentIndexChanged.connect(lambda _i: self._apply_order(keep_current=True))
        self.chk_show_avi.toggled.connect(self._on_show_avi_toggled)
        self.chk_show_xml_traj.toggled.connect(self.toggle_xml_trajectory)
        self.chk_show_xml_box.toggled.connect(lambda on: on and self.chk_show_yolo.setChecked(False))
        self.chk_show_yolo.toggled.connect(lambda on: on and self.chk_show_xml_box.setChecked(False))
        self.chk_show_xml_box.toggled.connect(self._on_prebox_toggled)
        self.chk_show_yolo.toggled.connect(self._on_prebox_toggled)
        # 側欄開關和圖片上方的勾選框是同一個設定
        for side, top in ((self.sw_xml, self.chk_show_xml_box), (self.sw_yolo, self.chk_show_yolo)):
            side.setChecked(not top.isChecked())
            side.setChecked(top.isChecked())
            side.toggled.connect(top.setChecked)
            top.toggled.connect(side.setChecked)
        self.spin_class.valueChanged.connect(lambda _v: self.on_padding_scale_changed())

        self.btn_mark_usable.clicked.connect(self.mark_usable)
        self.btn_mark_needs.clicked.connect(self.mark_needs_rebox)
        self.btn_mark_negative.clicked.connect(self.mark_negative_background)
        self.btn_mark_unknown.clicked.connect(self.mark_undefined)
        self.btn_prev.clicked.connect(self.prev_image)
        self.btn_next.clicked.connect(self.next_image)
        self.btn_undo.clicked.connect(self.undo_box)

        self.slider_bright.valueChanged.connect(self.update_display)
        self.slider_contrast.valueChanged.connect(self.update_display)
        self.slider_gamma.valueChanged.connect(self.update_display)
        self.slider_padding_scale.valueChanged.connect(self.on_padding_scale_changed)
        self.combo_shower.currentTextChanged.connect(self.on_feature_changed)
        self.btn_preset_weak.clicked.connect(lambda: self.apply_preset_bmp("weak"))
        self.btn_preset_reset.clicked.connect(lambda: self.apply_preset_bmp(None))
        self.btn_preset_strong.clicked.connect(lambda: self.apply_preset_bmp("strong"))
        self.btn_zoom_in.clicked.connect(self.canvas.zoom_in)
        self.btn_zoom_out.clicked.connect(self.canvas.zoom_out)
        self.btn_zoom_fit.clicked.connect(self._fit_both_canvases)
        self.btn_zoom_reset.clicked.connect(self.canvas.reset_zoom)
        self.btn_vid_play.clicked.connect(self._toggle_video)
        self.slider_vid_progress.sliderPressed.connect(self._vid_slider_pressed)
        self.slider_vid_progress.sliderMoved.connect(self._vid_slider_moved)
        self.slider_vid_progress.sliderReleased.connect(self._vid_slider_released)

        self.update_padding_scale_label()
        self._update_val_ratio_label()
        self._set_chip(self.chip_decision, "未審查", "#7d8b9c")
        self._set_chip(self.chip_agreement, rs.AGREEMENT_TEXT["no_yolo"], AGREEMENT_COLORS["no_yolo"])
        self._set_chip(self.chip_label, "按 W 存 0 個框", "#7d8b9c")
        self.update_review_stats_ui()

    def _decision_btn(self, key: str, text: str, bucket: str) -> "_NoScrollButton":
        color = BUCKET_COLORS[bucket]
        b = self._btn(f"{key}  {text}")
        b.setStyleSheet(
            f"QPushButton {{ background:{rgba(color, 0.16)}; border:1px solid {color}; color:#e6edf3;"
            f" font-weight:700; font-size:10pt; border-radius:8px; padding:6px 10px; }}"
            f" QPushButton:hover {{ background:{rgba(color, 0.35)}; }}"
            f" QPushButton:pressed {{ background:{color}; }}")
        return b

    @staticmethod
    def _set_chip(label: qlabel, text: str, color: str, filled: bool = False) -> None:
        label.setText(text)
        label.setStyleSheet(chip_style(color, filled))
        label.ensurePolished()
        bold = label.font()
        bold.setBold(True)
        label.setMinimumWidth(qfontmetrics(bold).horizontalAdvance(text) + px(28))

    def _annotator(self) -> str:
        return self.edit_annotator.text().strip() or "human"

    def _fit_both_canvases(self) -> None:
        self.canvas.fit_to_image()
        if self.grp_video.isVisible() and self.canvas_vid.pixmap_item:
            self.canvas_vid.fit_to_image()

    # ── 路徑 ────────────────────────────────────────────────────
    def _start_dir(self, current: str) -> str:
        return current or (str(EXAMPLE_DIR) if EXAMPLE_DIR.is_dir() else "")

    def set_sources(self, xml_dir=None, image_dir=None, avi_dir=None, output_root=None) -> None:
        """設定來源與輸出；沒給的維持原樣。XML、圖片只選一個時兩者共用同一個資料夾。"""
        if xml_dir:
            self.xml_dir = str(xml_dir)
            self._set_path(self.lbl_xml_dir, self.xml_dir)
        if image_dir:
            self.image_dir = str(image_dir)
            self._set_path(self.lbl_image_dir, self.image_dir)
        if self.xml_dir and not self.image_dir:
            self.image_dir = self.xml_dir
            self._set_path(self.lbl_image_dir, self.image_dir)
        if self.image_dir and not self.xml_dir:
            self.xml_dir = self.image_dir
            self._set_path(self.lbl_xml_dir, self.xml_dir)
        if avi_dir:
            self.avi_dir = str(avi_dir)
            self._index_avi_directory(self.avi_dir)
        elif (xml_dir or image_dir) and not self.avi_dir:
            self._index_avi_directory(self.image_dir)
        if output_root:
            self.output_root = str(output_root)
            self._set_path(self.lbl_output_root, self.output_root)
            self._prepare_output_dirs()
        if self.image_dir:
            self.scan_and_pair()

    @staticmethod
    def find_source_subdirs(root) -> dict:
        """在大資料夾裡找 XML、圖片、AVI 子資料夾：先看名字，再看裡面放什麼檔。找不到的是 None。"""
        root = path(root)
        names = {"xml": {"xml"}, "image": {"images", "image", "img", "imgs", "bmp", "圖片"},
                 "avi": {"avi", "video", "videos", "影片"}}
        exts = {"xml": (".xml",), "image": (".bmp",), "avi": (".avi",)}
        subs = sorted(d for d in root.iterdir() if d.is_dir()) if root.is_dir() else []
        found = {}
        for kind in names:
            hit = next((d for d in subs if d.name.lower() in names[kind]), None)
            if hit is None:
                hit = next((d for d in subs if any(f.suffix.lower() in exts[kind] for f in d.iterdir() if f.is_file())), None)
            if hit is None and root.is_dir() and any(f.suffix.lower() in exts[kind] for f in root.iterdir() if f.is_file()):
                hit = root   # 檔案直接放在大資料夾裡
            found[kind] = hit
        return found

    def set_source_root(self, root) -> bool:
        """選大資料夾：自動找子資料夾並設定來源。找不到 XML 也找不到圖片時回傳 False。"""
        found = self.find_source_subdirs(root)
        self._set_path(self.lbl_source_root, str(root))
        if not found["xml"] and not found["image"]:
            qmessagebox.warning(self, "找不到資料",
                                f"「{path(root).name}」裡找不到 XML 或圖片。\n\n"
                                "請選放資料的大資料夾，裡面要有這些子資料夾：\n"
                                "　XML　　 流星的 XML 檔\n　Images　 *P.bmp 圖片\n　AVI　　 原始影片（可以沒有）\n\n"
                                "例如選「範例資料」，不要點進裡面的 XML 或 Images。")
            return False
        self.xml_dir = self.image_dir = self.avi_dir = ""
        self.set_sources(xml_dir=found["xml"], image_dir=found["image"], avi_dir=found["avi"])
        missing = [n for k, n in (("xml", "XML"), ("image", "Images"), ("avi", "AVI")) if not found[k]]
        self.append_log(f"📂 {path(root).name}：找到 " + "、".join(
            f"{n}={found[k].name}" for k, n in (("xml", "XML"), ("image", "Images"), ("avi", "AVI")) if found[k])
            + (f"；沒有 {'、'.join(missing)}" if missing else ""))
        return True

    def select_source_root(self) -> None:
        d = qfiledialog.getExistingDirectory(self, "選擇放資料的大資料夾（例如「範例資料」）",
                                             str(path(self.image_dir).parent) if self.image_dir else str(APP_DIR))
        if d:
            self.set_source_root(d)

    def select_xml_dir(self) -> None:
        d = qfiledialog.getExistingDirectory(self, "選擇 XML 來源資料夾", self._start_dir(self.xml_dir))
        if d:
            self.set_sources(xml_dir=d)

    def select_image_dir(self) -> None:
        d = qfiledialog.getExistingDirectory(self, "選擇圖片根目錄", self._start_dir(self.image_dir))
        if d:
            self.set_sources(image_dir=d)

    def select_output_root(self) -> None:
        d = qfiledialog.getExistingDirectory(self, "選擇輸出根目錄", self._start_dir(self.output_root))
        if d:
            self.set_sources(output_root=d)

    def use_example_sources(self) -> None:
        self.set_source_root(EXAMPLE_DIR)

    def use_example_output(self) -> None:
        EXAMPLE_OUTPUT.mkdir(parents=True, exist_ok=True)
        self.set_sources(output_root=EXAMPLE_OUTPUT)

    def on_feature_changed(self, _text: str) -> None:
        # 每個資料集特徵有自己的標籤與審查紀錄，切換時重新載入
        if self.output_root:
            self._prepare_output_dirs()
            if self.image_items:
                self.scan_and_pair()

    def _val_ratio(self) -> float:
        return self.slider_val_ratio.value() / 100.0 if self.chk_split_val.isChecked() else 0.0

    def _update_val_ratio_label(self) -> None:
        split = self.chk_split_val.isChecked()
        self.slider_val_ratio.setEnabled(split)
        v = self.slider_val_ratio.value()
        self.lbl_val_ratio.setText(f"訓練 {100 - v}% · 驗證 {v}%" if split else "全部當訓練集")

    def _on_hardlink_toggled(self, checked: bool) -> None:
        if self.router is not None:
            self.router.use_hardlink = checked

    def _prepare_output_dirs(self) -> None:
        if not self.output_root:
            return
        self.feature_root = path(self.output_root) / self._get_feature_folder_name()
        self.report_dir = self.feature_root / rs.REPORT_FOLDER_NAME
        self.converted_label_dir = self.feature_root / rs.LABEL_FOLDER_NAME
        self.yolo_pred_dir = self.feature_root / rs.YOLO_PRED_FOLDER_NAME
        self.staging_root = self.feature_root / rs.STAGING_FOLDER_NAME
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.converted_label_dir.mkdir(parents=True, exist_ok=True)
        self.router = rs.StagingRouter(self.staging_root, self.chk_hardlink.isChecked())
        self._latest_decisions_path = self.report_dir / "latest_decisions.csv"

    def _get_feature_folder_name(self) -> str:
        raw = self.combo_shower.currentText().strip()
        token = raw.split()[0] if not raw.lower().startswith("general") else "General"
        return "".join(c for c in token if c not in '\\/:*?"<>|').strip() or "General"

    def append_log(self, message: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.txt_log.append(f"[{ts}] {message}")
        self.txt_log.verticalScrollBar().setValue(self.txt_log.verticalScrollBar().maximum())
        logging.info(message)

    # ── YOLO 預框選 ────────────────────────────────────────────
    def choose_yolo_model(self) -> None:
        model_path, _ = qfiledialog.getOpenFileName(
            self, "選擇預訓練 YOLO 權重", "", "YOLO 權重 (*.pt *.onnx *.engine *.torchscript);;所有檔案 (*)")
        if model_path:
            self.edit_yolo_model.setText(model_path)
            save_settings(yolo_model=model_path)

    def start_yolo_prelabel(self) -> None:
        if self.yolo_worker and self.yolo_worker.isRunning():
            return
        model_path = path(self.edit_yolo_model.text().strip())
        if not model_path.is_file():
            qmessagebox.warning(self, "尚未選擇模型", "請先選擇 YOLO 權重檔。")
            return
        if not self.image_dir or not self.output_root:
            qmessagebox.warning(self, "還差一步", "請先選擇圖片資料夾與輸出根目錄。")
            return
        self._prepare_output_dirs()
        self.yolo_worker = YoloPrelabelWorker(
            self.image_dir, str(self.yolo_pred_dir), str(self.feature_root),
            str(model_path), self.spin_yolo_confidence.value() / 100.0, self.chk_yolo_skip_existing.isChecked())
        self.yolo_worker.log_signal.connect(self.append_log)
        self.yolo_worker.progress_signal.connect(self.update_conversion_progress)
        self.yolo_worker.finished_signal.connect(self.on_yolo_prelabel_finished)
        self.progress_convert.setValue(0)
        self.lbl_yolo_status.setText("YOLO 預框選中…")
        self.btn_yolo_prelabel.setEnabled(False)
        self.progress_convert.show()
        self.btn_yolo_stop.show()
        self.btn_yolo_stop.setEnabled(True)
        self.yolo_worker.start()

    def stop_yolo_prelabel(self) -> None:
        if self.yolo_worker and self.yolo_worker.isRunning():
            self.yolo_worker.stop()
            self.btn_yolo_stop.setEnabled(False)
            self.lbl_yolo_status.setText("正在停止；目前這張處理完就會中止。")

    def on_yolo_prelabel_finished(self, message, total, success, failed) -> None:
        self.progress_convert.hide()
        self.btn_yolo_stop.hide()
        self.append_log(message)
        self.lbl_yolo_status.setText(message)
        self.btn_yolo_prelabel.setEnabled(True)
        if total:
            self.scan_and_pair()
            if self.image_items:
                c = sum(1 for it in self.image_items if it["agreement"] in ("disagree", "yolo_only", "xml_only"))
                self.append_log(f"🔍 YOLO × XML 比對：{c} 張有爭議，可把審查順序切到「爭議優先」")

    def update_conversion_progress(self, current, total, success, fail):
        self.progress_convert.setRange(0, max(1, total))
        self.progress_convert.setValue(current)
        self.lbl_yolo_status.setText(f"進度：{current}/{total}")

    def _resolve_xml_path(self, img_path: path, xml_index: Dict[str, List[path]]) -> Optional[path]:
        stem = img_path.stem
        candidates = [stem[:-1], stem] if stem.lower().endswith("p") else [stem]
        return rs.pick_indexed(xml_index, candidates, img_path.parent.name)

    # ── 掃描、恢復進度、排序 ────────────────────────────────────
    def _xml_prebox(self, item: Dict) -> List[str]:
        xp = item.get("xml_path")
        if not xp or not xp.exists():
            return []
        try:
            return [rs.convert_xml_to_yolo_line(xp, self.spin_class.value(), self.get_padding_scale())]
        except Exception:
            return []   # XML 沒有軌跡座標

    def _compute_agreement(self, item: Dict) -> None:
        yp = self.yolo_pred_dir / item["rel_dir"] / f"{item['img_path'].stem}.txt" if self.yolo_pred_dir else None
        item["yolo_path"] = yp
        yolo_boxes = rs.parse_yolo_boxes(rs.read_lines(yp)) if yp is not None and yp.exists() else None
        xml_boxes = rs.parse_yolo_boxes(self._xml_prebox(item)) if yolo_boxes is not None else []
        item["agreement"], item["agreement_iou"] = rs.compare_xml_yolo(xml_boxes, yolo_boxes)

    def scan_and_pair(self) -> None:
        if not self.image_dir:
            return
        self._prepare_output_dirs()
        image_root = path(self.image_dir).resolve()
        feature_root = self.feature_root.resolve() if self.feature_root else None
        label_root = self.converted_label_dir if self.converted_label_dir else image_root
        # 依檔名配對 .xml 與標籤，不要求它們和圖片在同一個子資料夾
        xml_index = rs.index_files(path(self.xml_dir), ".xml") if self.xml_dir else {}
        label_index = rs.index_files(label_root, ".txt") if label_root != image_root else {}
        items: List[Dict] = []
        for root, dirs, files in os.walk(image_root):
            root_path = path(root)
            if feature_root is not None and rs.is_relative_to(root_path.resolve(), feature_root):
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if d not in rs.TOOL_OUTPUT_DIR_NAMES]
            for fn in files:
                if not fn.lower().endswith("p.bmp"):
                    continue
                img_path = root_path / fn
                rel_dir = img_path.parent.relative_to(image_root)
                lp = label_root / rel_dir / f"{img_path.stem}.txt"
                if not lp.exists():
                    lp = rs.pick_indexed(label_index, [img_path.stem], img_path.parent.name) or lp
                xml_path = self._resolve_xml_path(img_path, xml_index)
                item = {"img_path": img_path, "lbl_path": lp, "rel_dir": rel_dir,
                        "xml_path": xml_path, "had_initial_xml_label": xml_path is not None}
                self._compute_agreement(item)
                items.append(item)
        if not items:
            self.image_items = []
            qmessagebox.warning(self, "找不到圖片", "所選資料夾內沒有 *P.bmp 圖片。")
            return
        self.image_items = items

        # 恢復進度：讀這個特徵資料夾的 latest_decisions.csv
        self.decisions = rs.load_latest_decisions(self._latest_decisions_path) if self._latest_decisions_path else {}
        resumed = sum(1 for it in items if str(it["img_path"]) in self.decisions)

        self.progress_review.setRange(0, len(items))
        self._init_session_decisions()
        self._apply_order(keep_current=False)
        if resumed:
            first = next((i for i, it in enumerate(self.image_items) if str(it["img_path"]) not in self.decisions), 0)
            self.current_index = first
            self.append_log(f"♻️ 已恢復 {resumed} 筆審查紀錄，從第 {first + 1} 張繼續")
        self.append_log(f"📂 掃描完成：{len(items)} 張")
        self.load_current()

    def _order_key(self):
        mode = self.combo_order.currentIndex()
        if mode == 1:
            return lambda it: (rs.AGREEMENT_PRIORITY.get(it["agreement"], 9), str(it["img_path"]).lower())
        if mode == 2:
            return lambda it: (str(it["img_path"]) in self.decisions, str(it["img_path"]).lower())
        return lambda it: str(it["img_path"]).lower()

    def _apply_order(self, keep_current: bool) -> None:
        if not self.image_items:
            return
        current = self.image_items[self.current_index]["img_path"] if keep_current and self.image_items else None
        self.image_items.sort(key=self._order_key())
        self.current_index = 0
        if current is not None:
            self.current_index = next((i for i, it in enumerate(self.image_items) if it["img_path"] == current), 0)
            self.load_current()

    # ── 決策紀錄 ────────────────────────────────────────────────
    def _init_session_decisions(self) -> None:
        self._session_start_time = datetime.datetime.now()
        self._session_decisions_written = 0
        self._decision_timestamps = []
        self._session_decisions_path = (
            self.report_dir / f"session_decisions_{self._session_start_time.strftime('%Y%m%d_%H%M%S')}.csv"
            if self.report_dir else None)

    def _record_decision(self, item: Dict, decision: Dict) -> None:
        now = datetime.datetime.now()
        self._decision_timestamps.append(now)
        if self._session_decisions_path is not None:
            rs.append_csv_rows(self._session_decisions_path, rs.SESSION_DECISION_FIELDS, [{
                "sample_id": decision["sample_id"],
                "bmp_path": str(item["img_path"]),
                "xml_path": str(item.get("xml_path") or ""),
                "subdir": decision["subdir"],
                "label": rs.CATEGORY_LABEL[decision["category"]],
                "label_source": "human_review",
                "annotator_id": self._annotator(),
                "labelled_at": now.isoformat(timespec="seconds"),
                "notes": decision["category"],
            }])
            self._session_decisions_written += 1
        if self._latest_decisions_path is not None:
            rs.write_csv_rows_atomic(self._latest_decisions_path, rs.LATEST_DECISION_FIELDS,
                                     rs.decisions_to_latest_rows(self.decisions))

    def _compute_eta(self) -> str:
        if not self._decision_timestamps or not self.image_items:
            return "—"
        now = datetime.datetime.now()
        recent = [t for t in self._decision_timestamps if t >= (now - datetime.timedelta(hours=1))]
        if len(recent) < 2:
            return "—"
        remaining = sum(1 for it in self.image_items if str(it["img_path"]) not in self.decisions)
        if remaining <= 0:
            return "已完成"
        per_sec = (len(recent) - 1) / max(1.0, (recent[-1] - recent[0]).total_seconds())
        minutes = remaining / per_sec / 60
        if minutes < 1:
            return "< 1 分鐘"
        return f"~{int(minutes)} 分鐘" if minutes < 60 else f"~{minutes / 60:.1f} 小時"

    # ── 顯示 ────────────────────────────────────────────────────
    def load_current(self) -> None:
        if not self.image_items:
            return
        item = self.image_items[self.current_index]
        total = len(self.image_items)
        self.lbl_filename.setText(f"{item['img_path'].name}")
        self.lbl_sampling_group.setText(f"{self.current_index + 1} / {total}")
        self.lbl_sampling_group.setToolTip(str(item["img_path"]))
        cv_img = cv2.imdecode(np.fromfile(str(item["img_path"]), dtype=np.uint8), cv2.IMREAD_COLOR)
        if cv_img is None:
            self.append_log(f"❌ 讀取失敗：{item['img_path']}")
            return
        self.canvas.set_image(self.apply_enhance(cv_img), reset_view=True, clear_boxes=True)
        self.prebox_suppressed = False
        # 已經審查過的圖：顯示存下來的框（綠色實線）
        lp = item["lbl_path"]
        saved = str(item["img_path"]) in self.decisions and lp.exists()
        self.current_yolo_lines = rs.read_lines(lp) if saved else []
        self.canvas.draw_label_boxes(self.current_yolo_lines)

        self.current_trajectory_points = []
        xp = item.get("xml_path")
        if xp and xp.exists():
            self.current_trajectory_points = rs.extract_xml_trajectory_points(xp)
            item["xml_has_paths"] = bool(self.current_trajectory_points)
        self.lbl_xml_empty_warning.setVisible(bool(xp) and not item.get("xml_has_paths", True))
        self.xml_prebox_lines = self._xml_prebox(item)
        yp = item.get("yolo_path")
        self.yolo_prebox_lines = rs.read_lines(yp) if yp is not None and yp.exists() else []

        self._refresh_xml_trajectory_overlay()
        self._refresh_preboxes()
        self._load_corresponding_avi()
        agreement = item.get("agreement", "no_yolo")
        text = rs.AGREEMENT_TEXT[agreement]
        if agreement in ("agree", "disagree"):
            text += f"  IoU {item.get('agreement_iou', 0):.2f}"
        self._set_chip(self.chip_agreement, f"YOLO×XML：{text}" if agreement != "no_yolo" else text,
                       AGREEMENT_COLORS[agreement])
        self._update_decision_chip(item)
        self.update_review_stats_ui()

    def _update_label_chip(self, note: str = "") -> None:
        lines = self._collect_current_submit_lines() if self.image_items else []
        text = f"按 W 存 {len(lines)} 個框" + (f" · {note}" if note else "")
        self._set_chip(self.chip_label, text, "#d29922" if note else ("#4c9aff" if lines else "#7d8b9c"))
        self.chip_label.setToolTip("\n".join(lines) or "沒有框：畫一個框，或按 E 標成背景")

    def _update_decision_chip(self, item: Dict) -> None:
        d = self.decisions.get(str(item["img_path"]))
        if d:
            self._set_chip(self.chip_decision, d["category_text"], BUCKET_COLORS[d["staging_bucket"]], filled=True)
        else:
            self._set_chip(self.chip_decision, "未審查", "#7d8b9c")

    def _enhance(self, image, brightness, contrast, gamma):
        return self.apply_brightness_contrast_gamma(image, brightness, contrast, gamma)

    def apply_enhance(self, cv_img):
        return self._enhance(cv_img, *self._get_vid_enhance_params())

    def apply_brightness_contrast_gamma(self, image, brightness, contrast, gamma):
        img = image.astype(np.int16) + brightness
        if contrast != 0:
            f = 131 * (contrast + 127) / (127 * (131 - contrast))
            img = img * f + 127 * (1 - f)
        img = np.clip(img, 0, 255).astype(np.uint8)
        if gamma != 1.0:
            table = np.array([((i / 255.0) ** (1 / gamma)) * 255 for i in range(256)]).astype("uint8")
            img = cv2.LUT(img, table)
        return img

    def _set_sliders(self, b, c, g) -> None:
        for sl, v in ((self.slider_bright, b), (self.slider_contrast, c), (self.slider_gamma, g)):
            sl.blockSignals(True)
            sl.setValue(int(v))
            sl.blockSignals(False)
        self.update_display()
        self._refresh_current_vid_frame()

    def _slider_values(self):
        return [self.slider_bright.value(), self.slider_contrast.value(), self.slider_gamma.value()]

    def open_enhance_settings(self) -> None:
        before = self._slider_values()
        dlg = PresetSettingsDialog(self.presets, self._set_sliders, self._slider_values, self)
        if dlg.exec() == qdialog.Accepted:
            self.presets = dlg.values()
            save_settings(presets=self.presets)
        self._set_sliders(*before)   # 預覽完回到原本的畫面

    def apply_preset_bmp(self, level=None):
        """稍微調亮／大幅調亮＝套用 ⚙ 存的三個數值；原圖＝全部歸零。之後還可以再手動拉滑桿。"""
        for b, lv in ((self.btn_preset_weak, "weak"), (self.btn_preset_strong, "strong"), (self.btn_preset_reset, None)):
            b.setChecked(lv == level)
        self._set_sliders(*(self.presets[level] if level else (0, 0, 100)))

    def get_padding_scale(self):
        return self.slider_padding_scale.value() / 100.0

    def update_padding_scale_label(self):
        self.lbl_padding_scale.setText(f"{self.get_padding_scale():.2f}x")

    def on_padding_scale_changed(self):
        self.update_padding_scale_label()
        if self.image_items:
            self.xml_prebox_lines = self._xml_prebox(self.image_items[self.current_index])
            self._refresh_preboxes()

    def toggle_xml_trajectory(self, checked):
        if not checked:
            self.canvas.clear_trajectory_points()
        else:
            self._refresh_xml_trajectory_overlay()

    def _refresh_xml_trajectory_overlay(self):
        if self.chk_show_xml_traj.isChecked() and self.current_trajectory_points:
            self.canvas.draw_trajectory_points(self.current_trajectory_points)
        else:
            self.canvas.clear_trajectory_points()

    def _on_prebox_toggled(self, _checked: bool) -> None:
        save_settings(show_xml_box=self.chk_show_xml_box.isChecked(), show_yolo_box=self.chk_show_yolo.isChecked())
        self._refresh_preboxes()

    def _active_preboxes(self) -> Tuple[List[str], List[str]]:
        """目前顯示中的預框（YOLO, XML）；按 S 之後這張不採用預框。"""
        if self.prebox_suppressed:
            return [], []
        yolo = self.yolo_prebox_lines if self.chk_show_yolo.isChecked() else []
        xml = self.xml_prebox_lines if self.chk_show_xml_box.isChecked() else []
        return yolo, xml

    def _refresh_preboxes(self):
        yolo, xml = self._active_preboxes()
        self.canvas.draw_reference_boxes("xml", xml, "XML", color_xml_box)
        self.canvas.draw_reference_boxes("yolo", yolo, "YOLO", color_yolo_box)
        if self.image_items:
            self._update_label_chip()

    def update_display(self):
        if not self.image_items:
            return
        img = cv2.imdecode(np.fromfile(str(self.image_items[self.current_index]["img_path"]), dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            self.canvas.set_image(self.apply_enhance(img), reset_view=False, clear_boxes=False)
        if self.current_yolo_lines and not self.canvas.original_box_items:
            self.canvas.draw_label_boxes(self.current_yolo_lines)
        self._refresh_current_vid_frame()

    # ── 審查操作 ────────────────────────────────────────────────
    def _collect_current_submit_lines(self) -> List[str]:
        """按 W 會存的框：自己畫的 → 已存的 → 目前開著的那種預框（XML 或 YOLO，兩者互斥）。"""
        iw = max(1, self.canvas.img_w)
        ih = max(1, self.canvas.img_h)
        cls = self.spin_class.value()
        drawn = [f"{cls} {((x1 + x2) / 2) / iw:.6f} {((y1 + y2) / 2) / ih:.6f} {(x2 - x1) / iw:.6f} {(y2 - y1) / ih:.6f}"
                 for x1, y1, x2, y2 in self.canvas.new_boxes_coords]
        yolo, xml = self._active_preboxes()
        return rs.merge_boxes(drawn, self.current_yolo_lines, yolo or xml)

    def mark_usable(self):
        if not self.image_items:
            return
        lines = self._collect_current_submit_lines()
        if not lines:
            self._update_label_chip("沒有框：先畫框或打開預框，沒有流星就按 E")
            return
        item = self.image_items[self.current_index]
        drawn = bool(self.canvas.new_boxes_coords)
        if not item.get("xml_path"):
            cat = "manual_no_xml"
        elif not drawn and lines == [" ".join(x.split()[:5]) for x in self.xml_prebox_lines]:
            cat = "usable_xml"
        else:
            cat = "reboxed"
        self._execute_decision(cat, write_lines=lines, manual_box=drawn)
        self.next_image()

    def mark_needs_rebox(self):
        if not self.image_items:
            return
        # 先分流到「要重標」，再清掉這張的框、隱藏預框，讓使用者重畫後按 W
        self._execute_decision("needs_rebox")
        lp = self.image_items[self.current_index]["lbl_path"]
        if lp.exists():
            try:
                lp.unlink()
            except OSError:
                pass
        self.current_yolo_lines = []
        self.prebox_suppressed = True
        self.canvas.clear_original_boxes()
        self.canvas.clear_new_boxes()
        self._refresh_preboxes()
        self._update_label_chip("畫好新框再按 W")

    def mark_negative_background(self):
        if self.image_items:
            self._execute_decision("negative_background", write_lines=[])
            self.next_image()

    def mark_undefined(self):
        if self.image_items:
            self._execute_decision("undefined")
            self.next_image()

    def undo_box(self):
        self.canvas.undo_last_new_box()
        if self.image_items:
            self._update_label_chip()

    def prev_image(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.load_current()

    def next_image(self):
        if not self.image_items:
            return
        if self.current_index < len(self.image_items) - 1:
            self.current_index += 1
            self.load_current()
        else:
            self.load_current()
            self.append_log("✅ 已到最後一張。")

    def _execute_decision(self, category: str, write_lines=None, manual_box: bool = False) -> None:
        if not self.image_items:
            return
        item = self.image_items[self.current_index]
        if write_lines is not None:
            rs.write_lines(item["lbl_path"], write_lines)
        key = str(item["img_path"])
        previous = self.decisions.get(key)
        bucket = rs.CATEGORY_BUCKET[category]
        staged_image = staged_label = ""
        if self.router is None:
            self.append_log("⚠️ 尚未選擇輸出根目錄，本筆只記錄分類，沒有分流。")
        else:
            try:
                staged_image, staged_label = self.router.route(item["img_path"], item["lbl_path"], item["rel_dir"],
                                                               bucket, previous)
            except Exception as exc:
                self.append_log(f"❌ 分流失敗 {item['img_path'].name}：{exc}")
        decision = {
            "category": category,
            "category_text": rs.CATEGORY_TEXT[category],
            "had_initial_xml_label": bool(item.get("had_initial_xml_label", False)),
            "manual_box": manual_box,
            "sample_id": item["img_path"].stem,
            "subdir": str(item["rel_dir"]),
            "staging_bucket": bucket,
            "staging_image": staged_image,
            "staging_label": staged_label,
            "decided_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        self.decisions[key] = decision
        self._record_decision(item, decision)
        if staged_image:
            self.append_log(f"📥 {item['img_path'].name} → {rs.STAGING_FOLDER_NAME}/{rs.STAGING_LAYOUT[bucket][0]}")
        self._update_decision_chip(item)
        self.update_review_stats_ui()

    def update_review_stats_ui(self):
        c = self._count_decisions()
        names = {str(it["img_path"]) for it in self.image_items}
        counts = {b: 0 for b in rs.STAGING_LAYOUT}
        for k, d in self.decisions.items():
            if k in names:
                counts[d["staging_bucket"]] = counts.get(d["staging_bucket"], 0) + 1
        pending = len(names) - sum(counts.values())
        for b, n in counts.items():
            self._set_chip(self.bucket_chips[b], f"{BUCKET_SHORT[b]} {n}", BUCKET_COLORS[b])
        self._set_chip(self.bucket_chips["pending"], f"未審 {pending}", "#4c9aff")
        self.progress_review.setValue(len(names) - pending)
        self.lbl_usable_rate.setText(
            f"XML 框直接能用 {c['usable_ratio_percent']:.0f}%　·　重畫 {c['reboxed']} 張　·　補標 {c['manual_no_xml']} 張")
        eta = self._compute_eta()
        self.lbl_eta.setText(f"預估還要 {eta}" if eta not in ("—", "已完成") else ("全部看完了" if eta == "已完成" else ""))

    def _count_decisions(self) -> Dict:
        usable_xml = reboxed = manual_no_xml = needs_only = neg_bg = undefined = xml_not_direct = xml_wrong = 0
        for d in self.decisions.values():
            cat = d.get("category", "")
            had = bool(d.get("had_initial_xml_label", True))
            if cat == "usable_xml":
                usable_xml += 1
            elif cat == "needs_rebox":
                needs_only += 1
                xml_not_direct += had
            elif cat == "reboxed":
                reboxed += 1
                xml_not_direct += had
            elif cat == "manual_no_xml":
                manual_no_xml += 1
            elif cat == "negative_background":
                neg_bg += 1
                if had:
                    xml_wrong += 1
                    xml_not_direct += 1
            elif cat == "undefined":
                undefined += 1
        denom = usable_xml + xml_not_direct
        return dict(usable_xml=usable_xml, xml_not_direct=xml_not_direct,
                    needs_rebox=needs_only + reboxed, reboxed=reboxed,
                    manual_no_xml=manual_no_xml, negative_background=neg_bg,
                    undefined=undefined, xml_wrong_meteor=xml_wrong,
                    reviewed=len(self.decisions), usable_ratio_percent=usable_xml / denom * 100 if denom else 0.0)

    # ── 邊距倍率建議 ────────────────────────────────────────────
    def _rebox_pairs(self) -> List[Tuple[path, str]]:
        pairs = []
        for item in self.image_items:
            d = self.decisions.get(str(item["img_path"]))
            if not d or d["category"] != "reboxed" or not d.get("manual_box") or not item.get("xml_path"):
                continue
            lines = rs.read_lines(path(d["staging_label"])) if d.get("staging_label") else []
            if len(lines) == 1:
                pairs.append((item["xml_path"], lines[0]))
        return pairs

    def suggest_padding(self) -> None:
        pairs = self._rebox_pairs()
        if len(pairs) < 3:
            qmessagebox.information(
                self, "樣本還不夠",
                f"需要至少 3 張「按 S 清掉、重畫成單一框、再按 W」的圖，目前有 {len(pairs)} 張。")
            return
        s = rs.suggest_padding_scale(pairs, self.get_padding_scale())
        if s is None:
            qmessagebox.information(self, "無法計算", "這些樣本的 XML 無法轉換，請看系統紀錄。")
            return
        reply = qmessagebox.question(
            self, "建議的邊距倍率",
            f"根據 {s.samples} 張你重畫的框：\n\n"
            f"建議倍率  {s.scale:.2f}x（目前 {self.get_padding_scale():.2f}x）\n"
            f"與人工框的平均 IoU  {s.mean_iou_current:.2f} → {s.mean_iou_suggested:.2f}\n\n"
            "要套用嗎？之後顯示的 XML 框會用新倍率重算；已存的標籤不會被改寫。",
            qmessagebox.Yes | qmessagebox.No)
        if reply == qmessagebox.Yes:
            self.slider_padding_scale.setValue(int(round(s.scale * 100)))
            self.append_log(f"📐 邊距倍率改為 {s.scale:.2f}x（{s.samples} 張樣本，IoU {s.mean_iou_current:.2f}→{s.mean_iou_suggested:.2f}）")

    # ── 打包資料集 ──────────────────────────────────────────────
    def collect_pack_entries(self, include_unreviewed: bool) -> Tuple[List[Tuple[path, path]], int, int]:
        entries, held, unreviewed = [], 0, 0
        for item in self.image_items:
            d = self.decisions.get(str(item["img_path"]))
            if d:
                if d["staging_bucket"] not in ("ready", "negative"):
                    held += 1
                    continue
                staged = path(d["staging_label"]) if d.get("staging_label") else None
                lbl = staged if staged is not None and staged.exists() else item["lbl_path"]
                if lbl.exists():
                    entries.append((item["img_path"], lbl))
            elif include_unreviewed and item["lbl_path"].exists():
                entries.append((item["img_path"], item["lbl_path"]))
                unreviewed += 1
        return entries, held, unreviewed

    def pack_dataset(self, dest: Optional[str] = None) -> None:
        if not self.image_items:
            return
        entries, held, unreviewed = self.collect_pack_entries(self.chk_pack_unreviewed.isChecked())
        if not entries:
            qmessagebox.warning(self, "沒有可打包的圖", "還沒有標成「可以訓練」或「背景」的圖。")
            return
        if dest is None:
            start = str(path(self.output_root) / "資料集") if self.output_root else ""
            dest = qfiledialog.getExistingDirectory(self, "選擇資料集輸出資料夾（建議新的空資料夾）", start)
            if not dest:
                return
            if path(dest).is_dir() and any(path(dest).iterdir()):
                reply = qmessagebox.question(self, "資料夾不是空的", "同名檔案會被覆蓋，確定要打包到這裡嗎？",
                                             qmessagebox.Yes | qmessagebox.No)
                if reply != qmessagebox.Yes:
                    return
        path(dest).mkdir(parents=True, exist_ok=True)
        res = rs.pack_yolo_dataset(entries, path(dest), self._val_ratio(), self.spin_class.value())
        msg = (f"train {res.train} 張、val {res.val} 張（其中背景 {res.negatives} 張）"
               + (f"，含未審查 {unreviewed} 張" if unreviewed else "")
               + (f"；待確認／要重標 {held} 張沒有打包" if held else ""))
        self.append_log(f"📦 打包完成：{dest}｜{msg}")
        warn = ("\n\n沒有切驗證集：訓練時會用訓練集本身來看成績。" if not self.chk_split_val.isChecked()
                else "\n\n⚠️ 驗證集是 0 張：圖太少或比例太低，可以調高比例或多標幾張。" if res.val == 0 else "")
        qmessagebox.information(self, "打包完成", f"{msg}\n\n設定檔：{res.yaml_path}{warn}")

    # ── AVI 索引 ────────────────────────────────────────────────
    def select_avi_dir(self) -> None:
        d = qfiledialog.getExistingDirectory(self, "選擇包含所有原始 AVI 的資料夾", self._start_dir(self.avi_dir))
        if not d:
            return
        self.avi_dir = d
        self._index_avi_directory(d)

    def _index_avi_directory(self, d: str) -> None:
        self.avi_index.clear()
        self.append_log("🎬 建立 AVI 索引中...")
        count = 0
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith(".avi"):
                    self.avi_index[os.path.splitext(f)[0]] = os.path.join(root, f)
                    count += 1
        self.lbl_avi_status.setText(f"{path(d).name} · {count} 部")
        self.lbl_avi_status.setToolTip(d)
        self.append_log(f"✅ AVI 索引完成：{count} 部")
        if self.image_items:
            self._load_corresponding_avi()

    def _find_avi_for_bmp(self, img_path: path) -> Optional[str]:
        """
        命名規則：BMP = M20251209_235300_P.bmp
                  AVI = M20251209_235300_.avi  （去掉末尾 _P 或 P）
        """
        stem = img_path.stem                      # M20251209_235300_P
        # 嘗試順序：去末尾 _P → 去末尾 P → 原始 stem
        candidates = []
        if stem.upper().endswith("_P"):
            candidates.append(stem[:-2] + "_")   # M20251209_235300_
            candidates.append(stem[:-2])          # M20251209_235300
        elif stem.upper().endswith("P"):
            candidates.append(stem[:-1])          # M20251209_235300
        candidates.append(stem)
        for c in candidates:
            if c in self.avi_index:
                return self.avi_index[c]
        return None

    def _on_show_avi_toggled(self, checked: bool) -> None:
        if checked:
            self.grp_video.show()
            if self.image_items:
                self._load_corresponding_avi()
        else:
            # 只有在 XML 有軌跡點的情況下才允許隱藏
            if self.image_items:
                xml_has_paths = self.image_items[self.current_index].get("xml_has_paths", True)
                if xml_has_paths:
                    self._stop_video()
                    self.grp_video.hide()
                else:
                    # XML 無軌跡點，強制保持開啟並恢復勾選
                    self.chk_show_avi.blockSignals(True)
                    self.chk_show_avi.setChecked(True)
                    self.chk_show_avi.blockSignals(False)
                    self.append_log("⚠️ XML 無軌跡點，AVI 播放器無法關閉")
            else:
                self._stop_video()
                self.grp_video.hide()

    def _load_corresponding_avi(self) -> None:
        if not self.image_items:
            return
        item = self.image_items[self.current_index]
        xml_has_paths = item.get("xml_has_paths", True)

        if not xml_has_paths:
            # XML 無軌跡：強制展開並勾選
            self.chk_show_avi.blockSignals(True)
            self.chk_show_avi.setChecked(True)
            self.chk_show_avi.blockSignals(False)
            self.grp_video.show()
        elif not self.chk_show_avi.isChecked():
            # XML 有軌跡且 user 沒勾選：隱藏
            self._stop_video()
            self.grp_video.hide()
            return
        else:
            # XML 有軌跡但 user 主動勾選：展開
            self.grp_video.show()

        avi_path = self._find_avi_for_bmp(item["img_path"])
        if avi_path:
            self._start_video(avi_path)
        else:
            self._stop_video()
            self.canvas_vid.scene.clear()
            self.canvas_vid.pixmap_item = None
            self.slider_vid_progress.setEnabled(False)
            self.lbl_vid_frame.setText("0 / 0")
            self.append_log(f"⚠️ 找不到對應 AVI：{item['img_path'].name}")

    # ── 播放控制 ────────────────────────────────────────────────
    def _start_video(self, avi_path: str) -> None:
        self._stop_video()
        self.cap = cv2.VideoCapture(avi_path)
        if not self.cap.isOpened():
            self.append_log(f"❌ 無法開啟 AVI：{avi_path}")
            return
        total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps   = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.slider_vid_progress.setRange(0, max(0, total - 1))
        self.slider_vid_progress.setEnabled(True)
        self.lbl_vid_frame.setText(f"0 / {total}")
        self.is_playing = True
        self.btn_vid_play.setText("⏸")
        self.video_timer.start(int(1000 / fps))

    def _stop_video(self) -> None:
        self.video_timer.stop()
        if self.cap:
            self.cap.release()
            self.cap = None
        self.is_playing = False
        self.btn_vid_play.setText("▶")

    def _toggle_video(self) -> None:
        if not self.cap:
            return
        self.is_playing = not self.is_playing
        if self.is_playing:
            fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
            self.video_timer.start(int(1000 / fps))
            self.btn_vid_play.setText("⏸")
        else:
            self.video_timer.stop()
            self.btn_vid_play.setText("▶")

    def _get_vid_enhance_params(self):
        return (self.slider_bright.value(),
                self.slider_contrast.value(),
                self.slider_gamma.value() / 100.0)

    def _render_vid_frame(self, frame: np.ndarray) -> None:
        b, c, g = self._get_vid_enhance_params()
        enhanced = self._enhance(frame, b, c, g)
        self.canvas_vid.set_image(enhanced, reset_view=False, clear_boxes=False)

    def _update_video_frame(self) -> None:
        if not self.cap or not self.cap.isOpened() or self.user_is_scrubbing:
            return
        ret, frame = self.cap.read()
        if not ret:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()
            if not ret:
                return
        cur   = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.slider_vid_progress.blockSignals(True)
        self.slider_vid_progress.setValue(cur)
        self.slider_vid_progress.blockSignals(False)
        self.lbl_vid_frame.setText(f"{cur} / {total}")
        self._render_vid_frame(frame)

    def _refresh_current_vid_frame(self) -> None:
        """增強參數改變時重繪目前靜止幀。"""
        if not self.cap or not self.cap.isOpened() or self.is_playing:
            return
        pos = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, pos - 1))
        ret, frame = self.cap.read()
        if ret:
            self._render_vid_frame(frame)

    # ── 拖曳軸 ──────────────────────────────────────────────────
    def _vid_slider_pressed(self) -> None:
        self.user_is_scrubbing = True
        self.video_timer.stop()

    def _vid_slider_moved(self, pos: int) -> None:
        if self.cap and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
            ret, frame = self.cap.read()
            if ret:
                total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                self.lbl_vid_frame.setText(f"{pos} / {total}")
                self._render_vid_frame(frame)

    def _vid_slider_released(self) -> None:
        self.user_is_scrubbing = False
        if self.is_playing:
            fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
            self.video_timer.start(int(1000 / fps))


    # ── 結案報告 ────────────────────────────────────────────────
    def build_summary(self) -> Dict:
        c = self._count_decisions()
        dur = int((datetime.datetime.now() - self._session_start_time).total_seconds() * 1000) if self._session_start_time else 0
        return {"timestamp": datetime.datetime.now().isoformat(), "annotator_id": self._annotator(),
                "total_images": len(self.image_items), "session_decisions_written": self._session_decisions_written,
                "duration_ms": dur, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in c.items()}}

    def save_summary_report(self) -> str:
        if not self.report_dir:
            return ""
        out = self.report_dir / f"review_summary_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(self.build_summary(), f, indent=2, ensure_ascii=False)
        self.append_log(f"📝 輸出結案報告：{out.name}")
        return str(out)


class TourStep:
    def __init__(self, title: str, text: str, target=None, before=None, demo=None, demo_label="", also=None):
        self.title = title
        self.text = text
        self.target = target   # () -> QWidget；None 代表置中顯示、不框任何東西
        self.also = also       # () -> [QWidget]：同時要照亮的其他區域
        self.before = before   # 顯示前要做的事，例如展開區塊
        self.demo = demo       # 「示範」按鈕：程式幫使用者做這一步
        self.demo_label = demo_label


class TourOverlay(qwidget):
    """逐步教學：畫面變暗，只亮出目前介紹的區域（可以直接點），旁邊放說明卡。"""

    def __init__(self, window: qmainwindow, steps: List[TourStep], on_finish):
        super().__init__(window)
        self.window_ = window
        self.steps = steps
        self.on_finish = on_finish
        self.index = 0
        self.hole: Optional[qrect] = None
        self.extra_holes: List[qrect] = []
        self.setFocusPolicy(qt.StrongFocus)

        self.card = qframe(self)
        self.card.setObjectName("tourCard")
        self.card.setStyleSheet(
            f"QFrame#tourCard {{ background:{C_CARD}; border:2px solid {C_ACCENT}; border-radius:14px; }}"
            " QLabel { border:none; background:transparent; }")
        self.card.setFixedWidth(lx(480))
        cl = qvboxlayout(self.card)
        cl.setContentsMargins(lx(20), px(16), px(20), px(16))
        cl.setSpacing(lx(10))
        self.lbl_step = qlabel()
        self.lbl_step.setStyleSheet(f"color:{C_ACCENT}; font-size:8.5pt; font-weight:700;")
        self.lbl_title = qlabel()
        self.lbl_title.setWordWrap(True)
        self.lbl_title.setStyleSheet("color:#e6edf3; font-size:13pt; font-weight:800;")
        self.lbl_text = qlabel()
        self.lbl_text.setWordWrap(True)
        self.lbl_text.setStyleSheet(f"color:{C_TEXT}; font-size:10pt;")
        btns = qhboxlayout()
        self.btn_skip = qpushbutton("跳過教學")
        self.btn_skip.setProperty("variant", "ghost")
        self.btn_back = qpushbutton("◀ 上一步")
        self.btn_next = qpushbutton("下一步 ▶")
        self.btn_next.setProperty("variant", "primary")
        self.btn_demo = qpushbutton()
        self.btn_demo.setProperty("variant", "soft")
        for b in (self.btn_skip, self.btn_back, self.btn_next, self.btn_demo):
            b.setFocusPolicy(qt.NoFocus)
        btns.addWidget(self.btn_skip)
        btns.addStretch()
        btns.addWidget(self.btn_back)
        btns.addWidget(self.btn_next)
        for w in (self.lbl_step, self.lbl_title, self.lbl_text, self.btn_demo):
            cl.addWidget(w)
        cl.addLayout(btns)
        self.btn_demo.clicked.connect(self._run_demo)
        self.btn_skip.clicked.connect(self.finish)
        self.btn_back.clicked.connect(lambda: self.go(self.index - 1))
        self.btn_next.clicked.connect(lambda: self.go(self.index + 1))

    def start(self, index: int = 0) -> None:
        self.setGeometry(self.window_.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.go(index)

    def _run_demo(self) -> None:
        step = self.steps[self.index]
        if step.demo:
            step.demo()
        self.setFocus()
        qtimer.singleShot(150, self.place)

    def go(self, index: int) -> None:
        if index >= len(self.steps):
            self.finish()
            return
        self.index = max(0, index)
        step = self.steps[self.index]
        if step.before:
            step.before()
        self.lbl_step.setText(f"{self.index + 1} / {len(self.steps)}")
        self.lbl_title.setText(step.title)
        self.lbl_text.setTextFormat(qt.RichText)
        self.lbl_text.setText(tutorial_html(step.text))
        # 換行後的實際高度，避免說明最後幾行被切掉
        self.lbl_text.setFixedHeight(self.lbl_text.heightForWidth(self.card.width() - lx(40)) + lx(4))
        self.btn_back.setEnabled(self.index > 0)
        self.btn_demo.setVisible(step.demo is not None)
        self.btn_demo.setText(f"示範：{step.demo_label}")
        self.btn_next.setText("開始使用 ✓" if self.index == len(self.steps) - 1 else "下一步 ▶")
        qtimer.singleShot(60, self.place)  # 等區塊展開、捲動完再量位置

    def place(self) -> None:
        if not self.isVisible():
            return
        self.setGeometry(self.window_.rect())
        step = self.steps[self.index]
        target = step.target() if step.target else None
        self.card.adjustSize()
        cw, ch = self.card.width(), self.card.height()
        gap = lx(16)
        self.extra_holes = []
        if target is None:
            self.hole = None
            x, y = (self.width() - cw) // 2, (self.height() - ch) // 2
        else:
            self.hole = self._rect_of(target)
            self.extra_holes = [self._rect_of(w) for w in (step.also() if step.also else []) if w.isVisible()]
            h = self.hole
            cands = [(h.right() + gap, h.top()), (h.left() - gap - cw, h.top()),       # 右、左
                     (h.left(), h.bottom() + gap), (h.left(), h.top() - gap - ch),     # 下、上
                     (h.right() + gap, h.bottom() - ch), (h.left() - gap - cw, h.bottom() - ch)]

            def fit(c):
                return (min(max(gap, c[0]), self.width() - cw - gap), min(max(gap, c[1]), self.height() - ch - gap))

            # 卡片不能蓋住任何一個照亮的區域
            ok = [fit(c) for c in cands
                  if not any(qrect(*fit(c), cw, ch).intersects(r) for r in [h] + self.extra_holes)]
            x, y = ok[0] if ok else fit(cands[0])
        self.card.move(x, y)
        # 亮起來的區域不擋滑鼠，使用者可以直接照著操作
        if self.hole is None:
            self.clearMask()
        else:
            region = qregion(self.rect()).subtracted(qregion(self.hole))
            for r in self.extra_holes:
                region = region.subtracted(qregion(r))
            self.setMask(region)
        self.update()

    def _rect_of(self, w) -> qrect:
        top_left = w.mapTo(self.window_, qpoint(0, 0))
        return qrect(top_left, w.size()).adjusted(-lx(6), -lx(6), lx(6), lx(6)).intersected(self.rect())

    def paintEvent(self, event) -> None:
        p = qpainter(self)
        p.setRenderHint(qpainter.Antialiasing)
        shade = qpainterpath()
        shade.addRect(qrectf(self.rect()))
        holes = ([self.hole] if self.hole is not None else []) + self.extra_holes
        for r in holes:
            hole = qpainterpath()
            hole.addRoundedRect(qrectf(r), px(12), px(12))
            shade = shade.subtracted(hole)
        p.fillPath(shade, qcolor(0, 0, 0, 175))
        p.setPen(qpen(qcolor(C_ACCENT), px(3)))
        for r in holes:
            p.drawRoundedRect(qrectf(r), px(12), px(12))

    def mousePressEvent(self, event) -> None:
        event.accept()  # 教學進行中不讓點到底下的按鈕

    def keyPressEvent(self, event) -> None:
        k = event.key()
        if k == qt.Key_Escape:
            self.finish()
        elif k in (qt.Key_Right, qt.Key_Return, qt.Key_Enter, qt.Key_Space):
            self.go(self.index + 1)
        elif k == qt.Key_Left:
            self.go(self.index - 1)
        else:
            self.window_.keyPressEvent(event)   # W/E/S/Q、X/Y 等快捷鍵照常可用
        event.accept()

    def finish(self) -> None:
        self.hide()
        self.deleteLater()
        self.on_finish()


class MainApplicationWindow(qmainwindow):
    def __init__(self, first_run_tour: bool = True):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1600, 980)
        self.setStyleSheet(dark_style)
        self.pipeline_widget = UnifiedPipelineWidget()
        self.setCentralWidget(self.pipeline_widget)
        self._help_overlay = HelpOverlayWidget(self)
        self._help_overlay.hide()
        self.tour: Optional[TourOverlay] = None
        if first_run_tour and not load_settings().get("tutorial_done"):
            qtimer.singleShot(400, self.start_tour)

    def _show_guide(self) -> None:
        if not load_settings().get("tutorial_done"):
            self.start_tour(0)
            return
        result = ChapterDialog(self).exec()
        if result >= 100:
            self.start_tour(result - 100)

    def _tour_steps(self) -> List[TourStep]:
        pw = self.pipeline_widget

        def section(title):
            def before():
                sec = pw.sections[title]
                sec.header.setChecked(True)
                # 等區塊展開、版面更新後再捲動，整個區塊才會在畫面內
                qtimer.singleShot(30, lambda: pw.left_scroll.ensureWidgetVisible(sec, 0, lx(20)))
            return dict(target=lambda: pw.sections[title], before=before)

        how = {
            "s1": dict(**section("1 · 來源"), demo=pw.use_example_sources, demo_label="幫我選範例資料"),
            "s2": dict(**section("1 · 來源"), demo=pw.use_example_output, demo_label="輸出選 範例資料\\輸出"),
            "s3": dict(**section("2 · 預框選"), demo=pw.start_yolo_prelabel, demo_label="跑 YOLO 預框選"),
            "s4": dict(**section("2 · 預框選")),
            "s5": dict(target=lambda: pw.action_bar, demo=pw.mark_usable, demo_label="按一次 W"),
            "light": dict(**section("4 · 影像"), also=lambda: [pw.grp_video], demo=lambda: pw.btn_preset_weak.click(), demo_label="稍微調亮"),
            "s6": dict(**section("3 · 審查")),
            "s7": dict(**section("5 · 輸出"), demo=lambda: pw.pack_dataset(str(EXAMPLE_OUTPUT / "資料集")),
                       demo_label="打包到 範例資料\\輸出\\資料集"),
        }
        steps = [TourStep("歡迎使用 B316 流星標註",
                          "用 `範例資料` 從頭走一遍，最後產出可以訓練 YOLO 的資料集。\n"
                          "- 亮起來的區域可以直接點\n"
                          "- 或按「示範」讓程式幫你做\n"
                          "> 隨時可以跳過，之後按「📖 教學」挑章節複習。")]
        steps += [TourStep(title, text, **how[key]) for key, title, text in TUTORIAL]
        steps.append(TourStep("隨時求助",
                              "按「📖 教學」（或 F2）打開章節目錄，點哪一章就從那一章開始。",
                              target=lambda: pw.btn_guide))
        return steps

    def start_tour(self, index: int = 0) -> None:
        if self.tour is not None:
            return
        self.tour = TourOverlay(self, self._tour_steps(), self._end_tour)
        self.tour.start(index)

    def _end_tour(self) -> None:
        self.tour = None
        save_settings(tutorial_done=True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.tour is not None:
            self.tour.place()

    def _toggle_help(self):
        if self._help_overlay.isVisible():
            self._help_overlay.hide()
            return
        geo = self.geometry()
        self._help_overlay.resize(lx(460), lx(520))
        self._help_overlay.move(geo.x() + (geo.width() - lx(460)) // 2, geo.y() + (geo.height() - lx(520)) // 2)
        self._help_overlay.show()
        self._help_overlay.raise_()

    def keyPressEvent(self, event) -> None:
        pw = self.pipeline_widget
        k = event.key()
        if k == qt.Key_F2:
            self._show_guide()
            return
        if k == qt.Key_F1 or (k == qt.Key_Slash and not event.modifiers()):
            self._toggle_help()
            return
        if k == qt.Key_Escape and self._help_overlay.isVisible():
            self._help_overlay.hide()
            return
        if (event.modifiers() & qt.ControlModifier) and k == qt.Key_Z:
            pw.undo_box()
            return
        toggles = {qt.Key_R: pw.chk_show_avi, qt.Key_X: pw.chk_show_xml_box, qt.Key_Y: pw.chk_show_yolo,
                   qt.Key_T: pw.chk_show_xml_traj}
        if k in toggles:
            toggles[k].setChecked(not toggles[k].isChecked())
            return
        actions = {
            qt.Key_A: pw.prev_image, qt.Key_Left: pw.prev_image,
            qt.Key_D: pw.next_image, qt.Key_Right: pw.next_image,
            qt.Key_W: pw.mark_usable, qt.Key_S: pw.mark_needs_rebox,
            qt.Key_E: pw.mark_negative_background, qt.Key_Q: pw.mark_undefined,
        }
        if k in actions:
            actions[k]()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        pw = self.pipeline_widget
        pw._stop_video()
        save_settings(annotator=pw._annotator())
        for worker in (pw.yolo_worker,):
            if worker and worker.isRunning():
                worker.stop()
                worker.wait()
        if pw.decisions:
            try:
                pw.save_summary_report()
            except Exception as exc:
                logging.error(f"結案報告寫入失敗：{exc}")
        event.accept()


if __name__ == "__main__":
    app = qapplication(sys.argv)
    window = MainApplicationWindow()
    window.showMaximized()
    sys.exit(app.exec())
