這是一份專業的 `README.md` 草稿，針對你發布 EXE 的需求量身打造。包含了 **英文版** 與 **繁體中文版**，並強調了「免安裝」與「操作流程」。

你可以直接將以下內容複製到你 GitHub Repo 的 `README.md` 文件中。

---

# ☄️ Meteor Studio Lite

**Meteor Studio Lite** is a lightweight, AI-assisted annotation tool designed specifically for astronomical meteor detection. Built with **PySide6** and **YOLOv11**, it streamlines the process of labeling, filtering, and refining meteor datasets using an Active Learning workflow.

This application is packaged as a standalone executable (`.exe`). **No Python installation or CUDA setup is required.**

*(Please upload a screenshot of your GUI here)*

## 📥 Download

You do not need to install Python or any libraries. Simply download the pre-compiled executable from the **Releases** page:

1. Go to the **[Releases](https://www.google.com/search?q=https://github.com/YOUR_USERNAME/YOUR_REPO_NAME/releases)** page on the right sidebar.
2. Download the latest `MeteorStudio_Lite_vX.X.zip` (or `.exe`).
3. Unzip the file and run `MeteorActiveStudio.exe`.

## ✨ Key Features

* **🚀 AI-Assisted Labeling:** Integrated YOLO inference to automatically detect meteors.
* **🛡️ Safe Staging Area:** Actions (Labeling/Filtering) are saved to a temporary buffer first, protecting your original dataset from accidental changes.
* **⚖️ Active Learning Workflow:**
* **Positive Mining (W):** Mark missed meteors and automatically oversample them (copy x10) to reinforce model learning.
* **Negative Mining (S):** Mark clouds/noise as negative samples (generate empty labels).


* **🎨 Image Enhancement:** Real-time Gamma/Brightness/Contrast adjustment to spot faint meteors without altering the file.
* **🔍 Smart Navigation:** Zoom (Ctrl+Wheel) and Pan images for precise bounding box creation.
* **⚡ Lightweight:** Optimized for CPU inference, removing heavy CUDA dependencies for easy deployment.

## 🎮 Controls & Hotkeys

| Key | Action | Description |
| --- | --- | --- |
| **W** | **Mark as Meteor** | Saves image to Staging (Positive) & generates label. |
| **S** | **Mark as Noise** | Saves image to Staging (Negative) & generates empty label. |
| **A** | **Previous Image** | Go to the previous image. |
| **D** | **Next Image** | Go to the next image. |
| **Del** | **Delete** | Delete the current image from the source. |
| **Ctrl + Z** | **Undo** | Undo the last bounding box action. |
| **Ctrl + Wheel** | **Zoom** | Zoom in/out at the mouse cursor. |

## 🔄 Workflow

1. **Load Data:** Click "Load Dir" to select your source images (`.bmp` supported) and "Load Model" to select your `.pt` file.
2. **Filter & Label:**
* If the AI misses a meteor: Draw a box manually and press **W**.
* If the AI mistakes a cloud/satellite for a meteor: Press **S** (this teaches the model "this is background").
* Adjust brightness sliders if the image is too dark.


3. **Review Log:** The side panel shows real-time logs of your actions.
4. **Commit:** Once finished, click **"Commit to Dataset"** to move processed files from the Staging Area to your actual Training Dataset.

---

# ☄️ 流星標註工作站 (輕量版)

**Meteor Studio Lite** 是一款專為流星影像偵測設計的 AI 輔助標註工具。結合了 **YOLOv11** 的強大推論能力與 **PySide6** 的圖形介面，幫助天文研究者快速篩選數據、修正模型誤判，並建立高品質的流星資料集。

本程式已打包為獨立執行檔 (`.exe`)，**無需安裝 Python 環境或顯卡驅動即可直接使用**。

## 📥 下載與安裝

請直接前往 GitHub 的 Release 頁面下載打包好的程式：

1. 點擊右側的 **[Releases](https://www.google.com/search?q=https://github.com/YOUR_USERNAME/YOUR_REPO_NAME/releases)** 連結。
2. 下載最新的 `MeteorStudio_Lite.zip`。
3. 解壓縮後，雙擊資料夾內的 `MeteorActiveStudio.exe` 即可啟動。

## ✨ 核心功能

* **🚀 AI 即時輔助：** 載入 YOLO 模型後，自動對圖片進行推論並畫出預測框。
* **🛡️ 安全暫存機制 (Staging)：** 所有的標註與分類操作會先存入「暫存區」，確認無誤後再「提交 (Commit)」至訓練集，避免汙染原始資料。
* **⚖️ 主動學習 (Active Learning)：**
* **W 鍵 (流星)：** 將漏抓的流星標記為正樣本，並自動執行倍增複製（Oversample），強化模型記憶。
* **S 鍵 (雜訊)：** 將誤判的雲層/飛機標記為負樣本（空標籤），降低誤判率。


* **🎨 影像增強：** 內建亮度/對比度即時調整滑桿，幫助肉眼識別極暗流星（Gamma Correction）。
* **🔍 縮放檢視：** 支援滑鼠滾輪縮放與拖曳，方便精細畫框。

## 🎮 快捷鍵說明

為了達到最高的篩選效率，建議左手放在鍵盤 WASD 位置，右手使用滑鼠。

| 按鍵 | 功能 | 說明 |
| --- | --- | --- |
| **W** | **標記為流星** | 將當前圖片存入暫存區 (正樣本)，如有畫框則保存座標。 |
| **S** | **標記為雜訊** | 將當前圖片存入暫存區 (負樣本)，自動生成空標籤文件。 |
| **A** | **上一張** | 切換至上一張圖片。 |
| **D** | **下一張** | 切換至下一張圖片。 |
| **Del** | **刪除** | 直接刪除該張圖片（針對壞檔或全黑圖）。 |
| **Ctrl + Z** | **復原** | 取消上一步的畫框操作。 |
| **Ctrl + 滾輪** | **縮放** | 以滑鼠為中心放大/縮小圖片。 |

## 🔄 操作流程

1. **載入資源：** 點選左上角的按鈕載入圖片資料夾（支援 `.bmp`）與 YOLO 模型檔 (`.pt`)。
2. **篩選與標註：**
* 看到模型漏抓？手動補框，按 **W**。
* 看到模型把雲當成流星？直接按 **S**。
* 圖片太暗看不清？調整左側滑桿。


3. **監控與提交：** 所有的操作都會顯示在右側 Log 區域。確認暫存區的資料無誤後，點擊 **「提交暫存區到訓練集」**，程式會自動將資料歸檔。

---

*Created by 3rskine for Meteor Detection Research.*