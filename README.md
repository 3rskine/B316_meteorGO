<div align="center">

# ☄️ B316 流星標註

**XML 軌跡 + YOLO 預框選 + 人工審查，一路做到可以直接訓練的 YOLO 資料集**

*A desktop annotation tool for meteor detection: pre-boxes from UFOCapture XML tracks and a YOLO model, fast keyboard review, and one-click YOLO dataset export.*

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt)-41CD52?logo=qt&logoColor=white)
![YOLO](https://img.shields.io/badge/Model-Ultralytics%20YOLO-111F68)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)

![主畫面](docs/images/main.png)

</div>

---

## 為什麼做這個工具

觀測站每晚會錄到大量流星影片，要訓練流星偵測模型，得先有人一張一張把流星框出來。
手動框又慢又容易不一致，但觀測軟體（UFOCapture）其實已經在 XML 裡記下流星的軌跡座標。

這個工具把兩種「免費的框」先畫好：

- **XML 框**：直接從軌跡座標算出來
- **YOLO 框**：用已訓練的模型先預測一次

審查的人只要對照原始影片，按一個鍵決定「可以訓練／背景／要重標／待確認」，最後一鍵打包成 YOLO 資料集。
新訓練出來的模型再拿回來做預框選，形成**越標越準的閉環**。

## ✨ 功能

| | |
|---|---|
| 📂 **一鍵載入** | 選一個大資料夾，自動找到 `XML/`、`Images/`、`AVI/` 子資料夾並用檔名配對 |
| 🟨🟦 **兩種預框** | XML 框與 YOLO 框用開關切換（互斥），按 W 直接存成標籤；自己畫的框永遠優先 |
| 🔍 **爭議優先** | 自動比對 XML 與 YOLO 的框（IoU），不一致的圖排在最前面先審 |
| 🎬 **影片並排** | 圖片旁邊同步播放同一顆流星的原始錄影，避免把飛機、雲、雜訊誤標成流星 |
| ⌨️ **鍵盤審查** | `W` 可以訓練 · `E` 背景 · `S` 要重標 · `Q` 待確認，按完自動存檔並跳下一張 |
| 🌗 **一鍵調亮** | 亮度／對比／暗部提亮，兩組自訂預設；只影響畫面，不改原始圖片 |
| 📐 **邊距校準** | 依人工重畫過的框，自動建議 XML 框最貼合的邊距倍率 |
| 📦 **打包資料集** | 依比例隨機切出驗證集（或全部當訓練集），產生 `images/`、`labels/`、`data.yaml` |
| 📖 **互動教學** | 第一次開啟自動進入聚光燈式導覽，用範例資料從頭做到產出訓練檔；之後可依章節複習 |
| 💾 **可中斷續做** | 每個決定都寫進 CSV 紀錄，關掉再開會從還沒看的那張接著做 |

<table>
<tr>
<td width="62%"><img src="docs/images/tour.png" alt="互動教學"><br><sub>互動教學：聚光燈同時照亮調整區與影片，亮起的區域可以直接操作</sub></td>
<td><img src="docs/images/preset.png" alt="調亮設定"><br><sub>自訂兩個調亮按鈕的數值，拖滑桿即時預覽</sub></td>
</tr>
</table>

## 🔄 流程

![B316 Meteor GO 系統架構，包含觀測資料、預框選、人工審查與資料集輸出](docs/images/system-architecture.png)


```mermaid
flowchart LR
    A["📂 原始資料<br/>XML · BMP · AVI"] --> B["🟨 XML 框<br/>軌跡 → 框"]
    A --> C["🟦 YOLO 預框選"]
    B --> D{"開關<br/>XML ⇄ YOLO"}
    C --> D
    B & C --> E["IoU 比對<br/>爭議優先"]
    D --> F["👀 人工審查<br/>圖片 + 影片並排"]
    E --> F
    F -->|W/E/S/Q| G["分流 + 紀錄"]
    G --> H["📦 YOLO 資料集"]
    H --> I["訓練新模型"]
    I -.更準的預框.-> C
    G -.校準邊距.-> B
```

更完整的架構與資料夾說明：[docs/標註管線架構.md](docs/標註管線架構.md)

## 🚀 快速開始

**需求**：Windows、Python 3.10 以上（安裝時勾選 *Add Python to PATH*）

```powershell
git clone https://github.com/3rskine/B316_meteorGO.git
cd B316_meteorGO
```

然後雙擊 **`一鍵啟動.bat`**。第一次會自動建立虛擬環境並安裝套件（PySide6、OpenCV、Ultralytics），之後直接開啟。

<details>
<summary>手動安裝</summary>

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python xml2label.py
```
</details>

第一次開啟會自動進入教學，跟著 8 個步驟用 `範例資料` 走一遍，就會在 `範例資料\輸出\資料集` 得到可以直接訓練的資料集：

```powershell
yolo detect train data=範例資料\輸出\資料集\data.yaml model=yolov8n.pt
```

> 範例影片（AVI）檔案較大，沒有放進 repo。沒有影片也能完成整個教學，只是右側不會顯示影片。

## 📁 輸出結構

```
輸出\
└ General\                  每個流星群一個資料夾（General / GEM / PER / SPO）
  ├ 00_報告與記錄\           決策紀錄 CSV、審查摘要
  ├ 01_XML轉換標籤\          存下來的 YOLO 標籤
  ├ 01_YOLO預測\             YOLO 預框選結果
  └ 02_待提交區\
    ├ W_可以訓練\  image\ label\
    ├ E_背景\      image\ label\
    ├ S_要重標\    image\ label\
    └ Q_待確認區\  （圖片直接放這一層）
資料集\                      images\ labels\（train / val）、data.yaml
```

## 🧱 專案結構

```
xml2label.py        桌面介面（PySide6）：載入、預框、審查、教學、打包
review_store.py     資料層：XML → YOLO 框、框合併、分流、紀錄、邊距建議、資料集打包（不依賴 Qt，可單獨測試）
tests/              pytest 測試
models/             預框選用的 YOLO 權重
範例資料/            教學用的 XML 與圖片
一鍵啟動.bat         自動建立環境並啟動
```

```powershell
pip install pytest
pytest tests
```

## 🗺️ 版本歷程

- **v2 · B316 流星標註**（目前）：整合 XML 軌跡預框、YOLO 預框、影片對照、爭議排序、分流紀錄、資料集打包與互動教學。
- **v1 · Meteor Studio Lite**：以 YOLO 輔助標註與主動學習為核心的輕量版，打包成單一執行檔（見 [v1.0.0 Release](../../releases/tag/v1.0.0)）。

## 🛠️ 技術

Python · PySide6 (Qt) · OpenCV · NumPy · Ultralytics YOLO / PyTorch · xml.etree · pytest
