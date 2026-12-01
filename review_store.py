"""流星標註工具的資料層：XML→YOLO 轉換、審查分流、決策紀錄、YOLO×XML 比對、資料集打包。

這個模組不依賴 Qt，可以單獨測試（見 tests/test_review_store.py）。
"""
from __future__ import annotations

import csv
import hashlib
import os
import shutil
import statistics
import xml.etree.ElementTree as et
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

# ── 資料夾配置 ──────────────────────────────────────────────────
REPORT_FOLDER_NAME = "00_報告與記錄"
LABEL_FOLDER_NAME = "01_XML轉換標籤"
YOLO_PRED_FOLDER_NAME = "01_YOLO預測"
STAGING_FOLDER_NAME = "02_待提交區"

# bucket → (資料夾名, 是否存標籤)
STAGING_LAYOUT: Dict[str, Tuple[str, bool]] = {
    "ready": ("W_可以訓練", True),
    "negative": ("E_背景", True),
    "needs_rebox": ("S_要重標", True),
    "undefined": ("Q_待確認區", False),
}
# 工具自己產生的資料夾；掃描圖片時一律跳過，避免把分流副本再讀回來
TOOL_OUTPUT_DIR_NAMES = {REPORT_FOLDER_NAME, LABEL_FOLDER_NAME, YOLO_PRED_FOLDER_NAME, STAGING_FOLDER_NAME}

# ── 審查分類 ────────────────────────────────────────────────────
CATEGORY_BUCKET = {
    "usable_xml": "ready", "reboxed": "ready", "manual_no_xml": "ready",
    "negative_background": "negative", "undefined": "undefined", "needs_rebox": "needs_rebox",
}
CATEGORY_TEXT = {
    "usable_xml": "直接可用 (XML)", "needs_rebox": "要重標", "reboxed": "已重框 (XML)",
    "manual_no_xml": "補標完成 (無 XML)", "negative_background": "背景", "undefined": "待確認",
}
CATEGORY_LABEL = {
    "usable_xml": "meteor", "reboxed": "meteor", "manual_no_xml": "meteor",
    "negative_background": "background", "undefined": "uncertain", "needs_rebox": "uncertain",
}

SESSION_DECISION_FIELDS = [
    "sample_id", "bmp_path", "xml_path", "subdir", "label", "label_source",
    "annotator_id", "labelled_at", "notes",
]
LATEST_DECISION_FIELDS = [
    "sample_id", "bmp_path", "subdir", "current_category", "current_label",
    "had_initial_xml_label", "manual_box", "staging_bucket", "staging_image_path", "staging_label_path", "updated_at",
]


def is_tool_output_dir(rel: Path) -> bool:
    return any(part in TOOL_OUTPUT_DIR_NAMES for part in rel.parts)


def is_relative_to(p: Path, parent: Path) -> bool:
    try:
        p.relative_to(parent)
        return True
    except ValueError:
        return False


def index_files(root: Path, suffix: str) -> Dict[str, List[Path]]:
    """遞迴找出 root 底下副檔名為 suffix（不分大小寫，例如 .xml）的檔案，依小寫檔名主幹建索引。
    XML 與圖片常放在不同子資料夾（例如 XML/ 與 Images/），只靠相對路徑會對不上。"""
    out: Dict[str, List[Path]] = {}
    suffix = suffix.lower()
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (REPORT_FOLDER_NAME, YOLO_PRED_FOLDER_NAME, STAGING_FOLDER_NAME)]
        for fn in files:
            if fn.lower().endswith(suffix):
                out.setdefault(fn[: -len(suffix)].lower(), []).append(Path(dirpath) / fn)
    return out


def pick_indexed(index: Dict[str, List[Path]], stems: Sequence[str], prefer_parent_name: str = "") -> Optional[Path]:
    """依序試每個 stem；同名多筆時優先選上層資料夾名稱相同的那筆。"""
    for stem in stems:
        hits = index.get(stem.lower())
        if hits:
            same = [h for h in hits if prefer_parent_name and h.parent.name.lower() == prefer_parent_name.lower()]
            return (same or sorted(hits))[0]
    return None


def write_lines(p: Path, lines: Sequence[str]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def read_lines(p: Path) -> List[str]:
    if not p.exists():
        return []
    with open(p, "r", encoding="utf-8") as f:
        return [ln.strip() for ln in f if ln.strip()]


# ── CSV ─────────────────────────────────────────────────────────
def read_csv_rows(p: Path) -> List[Dict[str, str]]:
    if not p.exists():
        return []
    with open(p, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def append_csv_rows(p: Path, fields: Sequence[str], rows: Iterable[Dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    exists = p.exists()
    with open(p, "a", encoding="utf-8-sig" if not exists else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fields), extrasaction="ignore")
        if not exists:
            w.writeheader()
        w.writerows(rows)


def write_csv_rows_atomic(p: Path, fields: Sequence[str], rows: Iterable[Dict]) -> None:
    """先寫暫存檔再取代，程式中途當掉也不會留下半份 CSV。"""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fields), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, p)


# ── XML ─────────────────────────────────────────────────────────
def extract_xml_trajectory_points(xml_path: Path) -> List[Tuple[float, float]]:
    if not xml_path.exists():
        return []
    try:
        paths = et.parse(xml_path).getroot().find("ufocapture_paths")
        if paths is None:
            return []
        return [
            (float(p.get("x", 0)), float(p.get("y", 0)))
            for p in paths.findall("uc_path")
            if p.get("x") is not None and p.get("y") is not None
        ]
    except Exception:
        return []


def convert_xml_to_yolo_line(xml_file: Path, class_id: int, padding_scale: float) -> str:
    root = et.parse(xml_file).getroot()
    if root.tag != "ufocapture_record":
        raise ValueError(f"非預期 root tag: {root.tag}")
    cx_str, cy_str = root.get("cx"), root.get("cy")
    if not cx_str or not cy_str:
        raise ValueError("缺少 cx/cy")
    cx, cy = float(cx_str), float(cy_str)
    paths = root.find("ufocapture_paths")
    if paths is None or len(paths) == 0:
        raise ValueError("ufocapture_paths 為空")

    x_coords, y_coords, pixel_values = [], [], []
    for uc in paths.findall("uc_path"):
        xv, yv, pv = uc.get("x"), uc.get("y"), uc.get("pixel")
        if xv and yv:
            x_coords.append(float(xv))
            y_coords.append(float(yv))
        if pv:
            try:
                v = float(pv)
                if v > 0:
                    pixel_values.append(v)
            except ValueError:
                pass
    if not x_coords:
        raise ValueError("無有效軌跡座標")

    safe_scale = max(0.1, float(padding_scale))
    robust_pixel = float(np.percentile(np.array(pixel_values, dtype=np.float32), 70)) if pixel_values else 1.0
    padding = max(0.8, min(12.0, robust_pixel * safe_scale))

    xmin = max(0, min(x_coords) - padding)
    xmax = min(cx, max(x_coords) + padding)
    ymin = max(0, min(y_coords) - padding)
    ymax = min(cy, max(y_coords) + padding)
    box_w, box_h = xmax - xmin, ymax - ymin
    norm_x = max(0.0, min(1.0, (xmin + box_w / 2) / cx))
    norm_y = max(0.0, min(1.0, (ymin + box_h / 2) / cy))
    norm_w = max(0.0, min(1.0, box_w / cx))
    norm_h = max(0.0, min(1.0, box_h / cy))
    return f"{class_id} {norm_x:.6f} {norm_y:.6f} {norm_w:.6f} {norm_h:.6f}"


# ── YOLO 幾何與比對 ─────────────────────────────────────────────
Box = Tuple[float, float, float, float]  # 正規化 cx, cy, w, h


def parse_yolo_boxes(lines: Iterable[str]) -> List[Box]:
    boxes = []
    for line in lines:
        parts = line.split()
        if len(parts) < 5:
            continue
        try:
            boxes.append(tuple(float(v) for v in parts[1:5]))  # type: ignore[arg-type]
        except ValueError:
            continue
    return boxes


def iou(a: Box, b: Box) -> float:
    ax1, ay1, ax2, ay2 = a[0] - a[2] / 2, a[1] - a[3] / 2, a[0] + a[2] / 2, a[1] + a[3] / 2
    bx1, by1, bx2, by2 = b[0] - b[2] / 2, b[1] - b[3] / 2, b[0] + b[2] / 2, b[1] + b[3] / 2
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def merge_boxes(*groups: Sequence[str], overlap: float = 0.1) -> List[str]:
    """按 W 時要存的框。groups 依優先序排（自己畫的 → YOLO → XML）：
    後面的框只要和前面任何一個框重疊（IoU > overlap），就當成同一顆流星而不再加入。"""
    kept: List[str] = []
    kept_boxes: List[Box] = []
    for group in groups:
        for line in group:
            boxes = parse_yolo_boxes([line])
            if not boxes:
                continue
            if any(iou(boxes[0], k) > overlap for k in kept_boxes):
                continue
            kept.append(" ".join(line.split()[:5]))
            kept_boxes.append(boxes[0])
    return kept


AGREEMENT_TEXT = {
    "disagree": "框不一致", "yolo_only": "只有 YOLO 有框", "xml_only": "只有 XML 有框",
    "both_empty": "兩邊都沒框", "agree": "一致", "no_yolo": "尚無 YOLO 預測",
}
# 數字越小越該優先人工看
AGREEMENT_PRIORITY = {"disagree": 0, "yolo_only": 1, "xml_only": 2, "both_empty": 3, "agree": 4, "no_yolo": 5}


def compare_xml_yolo(xml_boxes: List[Box], yolo_boxes: Optional[List[Box]], iou_threshold: float = 0.3) -> Tuple[str, float]:
    """回傳 (一致性類別, 最佳 IoU)。yolo_boxes 為 None 代表還沒跑 YOLO。"""
    if yolo_boxes is None:
        return "no_yolo", 0.0
    if not xml_boxes and not yolo_boxes:
        return "both_empty", 0.0
    if not yolo_boxes:
        return "xml_only", 0.0
    if not xml_boxes:
        return "yolo_only", 0.0
    best = max(iou(a, b) for a in xml_boxes for b in yolo_boxes)
    return ("agree" if best >= iou_threshold else "disagree"), best


# ── 邊距倍率建議 ────────────────────────────────────────────────
@dataclass
class PaddingSuggestion:
    scale: float
    samples: int
    mean_iou_suggested: float
    mean_iou_current: float


def suggest_padding_scale(pairs: Sequence[Tuple[Path, str]], current_scale: float,
                          grid: Sequence[float] = tuple(round(0.20 + 0.01 * i, 2) for i in range(101))) -> Optional[PaddingSuggestion]:
    """pairs = [(xml_path, 人工修正後的單一框 YOLO line)]；找出讓 XML 框最貼近人工框的倍率。"""
    best_scales, used = [], []
    for xml_path, user_line in pairs:
        user = parse_yolo_boxes([user_line])
        if not user:
            continue
        try:
            scores = [(iou(parse_yolo_boxes([convert_xml_to_yolo_line(xml_path, 0, s)])[0], user[0]), s) for s in grid]
        except Exception:
            continue
        best_scales.append(max(scores)[1])
        used.append((xml_path, user[0]))
    if not used:
        return None
    scale = round(statistics.median(best_scales), 2)

    def mean_iou(s: float) -> float:
        return statistics.fmean(iou(parse_yolo_boxes([convert_xml_to_yolo_line(x, 0, s)])[0], u) for x, u in used)

    return PaddingSuggestion(scale, len(used), mean_iou(scale), mean_iou(current_scale))


# ── 分流 ────────────────────────────────────────────────────────
class StagingRouter:
    """把審查結果放進 02_待提交區/<bucket>/image|label（Q_待確認區 沒有標籤，圖片直接放第一層）；改判時移除舊位置的副本。"""

    def __init__(self, staging_root: Path, use_hardlink: bool = False):
        self.staging_root = staging_root
        self.use_hardlink = use_hardlink
        self.dirs: Dict[str, Dict[str, Optional[Path]]] = {}
        for bucket, (folder, has_label) in STAGING_LAYOUT.items():
            root = staging_root / folder
            d = {"root": root, "image": root / "image" if has_label else root,
                 "label": root / "label" if has_label else None}
            d["image"].mkdir(parents=True, exist_ok=True)
            if d["label"] is not None:
                d["label"].mkdir(parents=True, exist_ok=True)
            self.dirs[bucket] = d

    def _place_image(self, src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            dst.unlink()
        if self.use_hardlink:
            try:
                os.link(src, dst)  # 同一顆硬碟時不佔額外空間；圖片不會被改寫，所以連結是安全的
                return
            except OSError:
                pass
        shutil.copy2(src, dst)

    def remove(self, staged: str) -> None:
        """只刪 02_待提交區 裡的檔案，絕不碰原始圖片或工作標籤。"""
        if not staged:
            return
        p = Path(staged)
        if p.exists() and is_relative_to(p.resolve(), self.staging_root.resolve()):
            p.unlink()

    def route(self, img_path: Path, lbl_path: Path, rel_dir: Path, bucket: str,
              previous: Optional[Dict] = None) -> Tuple[str, str]:
        d = self.dirs[bucket]
        image_dst = d["image"] / rel_dir / img_path.name
        label_dst = d["label"] / rel_dir / f"{img_path.stem}.txt" if d["label"] is not None else None

        if previous:
            for key, new in (("staging_image", image_dst), ("staging_label", label_dst)):
                old = previous.get(key, "")
                if old and (new is None or Path(old) != new):
                    self.remove(old)

        self._place_image(img_path, image_dst)
        label_written = ""
        if label_dst is not None:
            if lbl_path.exists():
                label_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(lbl_path, label_dst)
                label_written = str(label_dst)
            elif label_dst.exists():
                label_dst.unlink()
        return str(image_dst), label_written


# ── 進度恢復 ────────────────────────────────────────────────────
def load_latest_decisions(p: Path) -> Dict[str, Dict]:
    """latest_decisions.csv → {bmp_path: decision}，格式與審查時寫入的一致。"""
    out = {}
    for row in read_csv_rows(p):
        bmp = row.get("bmp_path", "")
        cat = row.get("current_category", "")
        if not bmp or cat not in CATEGORY_BUCKET:
            continue
        out[bmp] = {
            "category": cat,
            "category_text": CATEGORY_TEXT[cat],
            "had_initial_xml_label": row.get("had_initial_xml_label", "True") == "True",
            "manual_box": row.get("manual_box", "False") == "True",
            "sample_id": row.get("sample_id", ""),
            "subdir": row.get("subdir", ""),
            "staging_bucket": row.get("staging_bucket", CATEGORY_BUCKET[cat]),
            "staging_image": row.get("staging_image_path", ""),
            "staging_label": row.get("staging_label_path", ""),
            "decided_at": row.get("updated_at", ""),
        }
    return out


def decisions_to_latest_rows(decisions: Dict[str, Dict]) -> List[Dict]:
    return [{
        "sample_id": d.get("sample_id", ""),
        "bmp_path": bmp,
        "subdir": d.get("subdir", ""),
        "current_category": d.get("category", ""),
        "current_label": CATEGORY_LABEL.get(d.get("category", ""), "uncertain"),
        "had_initial_xml_label": str(bool(d.get("had_initial_xml_label", False))),
        "manual_box": str(bool(d.get("manual_box", False))),
        "staging_bucket": d.get("staging_bucket", ""),
        "staging_image_path": d.get("staging_image", ""),
        "staging_label_path": d.get("staging_label", ""),
        "updated_at": d.get("decided_at", ""),
    } for bmp, d in decisions.items()]


# ── 打包 YOLO 資料集 ────────────────────────────────────────────
@dataclass
class PackResult:
    train: int
    val: int
    negatives: int
    yaml_path: Path


def _is_val(stem: str, val_ratio: float) -> bool:
    # 依檔名雜湊切分：同一張圖每次打包都落在同一邊，不會因重打包而洩漏
    h = int(hashlib.md5(stem.encode("utf-8")).hexdigest()[:8], 16)
    return (h % 10000) < val_ratio * 10000


def pack_yolo_dataset(entries: Sequence[Tuple[Path, Path]], dest: Path, val_ratio: float,
                      meteor_class_id: int) -> PackResult:
    """entries = [(image, label)]；輸出 ultralytics 可直接讀的 images/、labels/ 與 data.yaml。"""
    used_names: Dict[str, int] = {}
    train = val = negatives = 0
    max_cls = meteor_class_id
    for image, label in entries:
        stem = image.stem
        n = used_names.get(stem, 0)
        used_names[stem] = n + 1
        name = stem if n == 0 else f"{stem}__{n}"
        split = "val" if _is_val(stem, val_ratio) else "train"
        lines = read_lines(label)
        if not lines:
            negatives += 1
        for ln in lines:
            try:
                max_cls = max(max_cls, int(ln.split()[0]))
            except (ValueError, IndexError):
                pass
        img_dst = dest / "images" / split / f"{name}{image.suffix}"
        lbl_dst = dest / "labels" / split / f"{name}.txt"
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image, img_dst)
        write_lines(lbl_dst, lines)
        if split == "val":
            val += 1
        else:
            train += 1
    names = "\n".join(
        f"  {i}: {'meteor' if i == meteor_class_id else f'class{i}'}" for i in range(max_cls + 1)
    )
    yaml_path = dest / "data.yaml"
    yaml_path.write_text(
        # 沒切驗證集時 val 指向訓練集，ultralytics 才能照常訓練
        f"path: {dest.resolve().as_posix()}\ntrain: images/train\nval: images/{'val' if val else 'train'}\nnames:\n{names}\n",
        encoding="utf-8",
    )
    return PackResult(train, val, negatives, yaml_path)
