import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import review_store as rs  # noqa: E402

XML = """<?xml version="1.0" encoding="UTF-8" ?>
<ufocapture_record cx="640" cy="480">
  <ufocapture_paths hit="3">
    <uc_path pixel="6" x="100.0" y="100.0"></uc_path>
    <uc_path pixel="6" x="120.0" y="110.0"></uc_path>
    <uc_path pixel="6" x="140.0" y="120.0"></uc_path>
  </ufocapture_paths>
</ufocapture_record>
"""


def _sample(tmp_path, name="M1_P"):
    img = tmp_path / "src" / f"{name}.bmp"
    img.parent.mkdir(parents=True, exist_ok=True)
    img.write_bytes(b"BM-fake")
    lbl = tmp_path / "labels" / f"{name}.txt"
    rs.write_lines(lbl, ["0 0.5 0.5 0.1 0.1"])
    return img, lbl


def _files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_each_bucket_lands_in_its_folder(tmp_path):
    router = rs.StagingRouter(tmp_path / "stage")
    img, lbl = _sample(tmp_path)
    for bucket, (folder, has_label) in rs.STAGING_LAYOUT.items():
        image_dst, label_dst = router.route(img, lbl, Path("."), bucket)
        expected = tmp_path / "stage" / folder / ("image" if has_label else "") / img.name
        assert Path(image_dst) == expected
        assert bool(label_dst) == has_label


def test_redecision_moves_instead_of_duplicating(tmp_path):
    router = rs.StagingRouter(tmp_path / "stage")
    img, lbl = _sample(tmp_path)
    first = dict(zip(("staging_image", "staging_label"), router.route(img, lbl, Path("."), "needs_rebox")))
    router.route(img, lbl, Path("."), "ready", previous=first)
    assert _files(tmp_path / "stage") == ["W_可以訓練/image/M1_P.bmp", "W_可以訓練/label/M1_P.txt"]


def test_remove_never_touches_files_outside_staging(tmp_path):
    router = rs.StagingRouter(tmp_path / "stage")
    img, _ = _sample(tmp_path)
    router.remove(str(img))
    assert img.exists()


def test_hardlink_option_still_produces_the_file(tmp_path):
    router = rs.StagingRouter(tmp_path / "stage", use_hardlink=True)
    img, lbl = _sample(tmp_path)
    image_dst, _ = router.route(img, lbl, Path("."), "undefined")
    assert Path(image_dst).read_bytes() == img.read_bytes()


def test_latest_decisions_round_trip(tmp_path):
    decisions = {"C:/a/M1_P.bmp": {
        "category": "reboxed", "had_initial_xml_label": True, "sample_id": "M1_P", "subdir": ".",
        "staging_bucket": "ready", "staging_image": "x.bmp", "staging_label": "x.txt", "decided_at": "t",
    }}
    p = tmp_path / "latest.csv"
    rs.write_csv_rows_atomic(p, rs.LATEST_DECISION_FIELDS, rs.decisions_to_latest_rows(decisions))
    loaded = rs.load_latest_decisions(p)
    assert loaded["C:/a/M1_P.bmp"]["category"] == "reboxed"
    assert loaded["C:/a/M1_P.bmp"]["staging_label"] == "x.txt"
    assert loaded["C:/a/M1_P.bmp"]["had_initial_xml_label"] is True


def test_compare_xml_yolo_categories():
    box = (0.5, 0.5, 0.2, 0.2)
    far = (0.1, 0.1, 0.05, 0.05)
    assert rs.compare_xml_yolo([box], None)[0] == "no_yolo"
    assert rs.compare_xml_yolo([box], [box])[0] == "agree"
    assert rs.compare_xml_yolo([box], [far])[0] == "disagree"
    assert rs.compare_xml_yolo([box], [])[0] == "xml_only"
    assert rs.compare_xml_yolo([], [box])[0] == "yolo_only"
    assert rs.compare_xml_yolo([], [])[0] == "both_empty"


def test_padding_suggestion_recovers_the_scale_humans_used(tmp_path):
    xml = tmp_path / "m.xml"
    xml.write_text(XML, encoding="utf-8")
    human_lines = [rs.convert_xml_to_yolo_line(xml, 0, 1.0)] * 3
    s = rs.suggest_padding_scale([(xml, ln) for ln in human_lines], current_scale=0.55)
    assert s is not None and abs(s.scale - 1.0) <= 0.05
    assert s.mean_iou_suggested > s.mean_iou_current


def test_pack_yolo_dataset_writes_ultralytics_layout(tmp_path):
    entries = []
    for i in range(20):
        img, lbl = _sample(tmp_path, f"M{i}_P")
        if i % 4 == 0:
            rs.write_lines(lbl, [])
        entries.append((img, lbl))
    res = rs.pack_yolo_dataset(entries, tmp_path / "ds", val_ratio=0.2, meteor_class_id=0)
    assert res.train + res.val == 20 and res.negatives == 5
    assert len(list((tmp_path / "ds/images").rglob("*.bmp"))) == 20
    assert "0: meteor" in res.yaml_path.read_text(encoding="utf-8")
    again = rs.pack_yolo_dataset(entries, tmp_path / "ds2", val_ratio=0.2, meteor_class_id=0)
    assert (again.train, again.val) == (res.train, res.val)


def test_tool_output_dirs_are_recognised():
    assert rs.is_tool_output_dir(Path("GEM/02_待提交區/W_可以訓練/image"))
    assert not rs.is_tool_output_dir(Path("2022/10"))


def test_xml_in_sibling_folder_is_found_by_filename(tmp_path):
    # 使用者的版面：範例資料/XML/*.xml 與 範例資料/Images/*P.bmp
    (tmp_path / "XML").mkdir()
    (tmp_path / "XML" / "M20221003_181744_Lulin_NB.xml").write_text(XML, encoding="utf-8")
    (tmp_path / "XML" / "notes.txt").write_text("x", encoding="utf-8")
    index = rs.index_files(tmp_path, ".xml")
    hit = rs.pick_indexed(index, ["M20221003_181744_Lulin_NB", "M20221003_181744_Lulin_NBP"], "Images")
    assert hit == tmp_path / "XML" / "M20221003_181744_Lulin_NB.xml"
    assert len(rs.extract_xml_trajectory_points(hit)) == 3


def _streak_image(tmp_path, pts_on_xml):
    """合成一張 200x200 影像：(40,160)→(160,40) 的亮痕，XML 只記錄中間一段。"""
    import cv2
    import numpy as np
    img = np.full((200, 200), 30, np.uint8)
    cv2.line(img, (40, 160), (160, 40), 220, 2)
    pts = "".join(f'<uc_path pixel="4" x="{x}" y="{y}"></uc_path>' for x, y in pts_on_xml)
    xml = tmp_path / "s.xml"
    xml.write_text(f'<ufocapture_record cx="200" cy="200"><ufocapture_paths>{pts}</ufocapture_paths></ufocapture_record>',
                   encoding="utf-8")
    return xml, img


def test_merge_boxes_keeps_one_box_per_meteor():
    drawn = ["0 0.50 0.50 0.10 0.10"]
    yolo = ["0 0.51 0.50 0.10 0.10", "0 0.20 0.20 0.05 0.05"]
    xml = ["0 0.21 0.20 0.06 0.06", "0 0.80 0.80 0.05 0.05"]
    # 自己畫的蓋掉重疊的 YOLO；YOLO 蓋掉重疊的 XML；不重疊的都留下
    assert rs.merge_boxes(drawn, yolo, xml) == [drawn[0], yolo[1], xml[1]]
    # 只開 XML 時就是 XML 原本的框
    assert rs.merge_boxes([], [], xml) == xml


def test_pack_without_validation_split_points_val_at_train(tmp_path):
    img = tmp_path / "a" / "M1P.bmp"
    img.parent.mkdir()
    img.write_bytes(b"x")
    lbl = tmp_path / "a" / "M1P.txt"
    rs.write_lines(lbl, ["0 0.5 0.5 0.1 0.1"])
    res = rs.pack_yolo_dataset([(img, lbl)], tmp_path / "ds", 0.0, 0)
    assert (res.train, res.val) == (1, 0)
    assert "val: images/train" in res.yaml_path.read_text(encoding="utf-8")
