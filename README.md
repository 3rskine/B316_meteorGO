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

```mermaid
---
config:
  theme: neutral
  flowchart:
    curve: linear
    htmlLabels: false
    nodeSpacing: 24
    rankSpacing: 40
---
flowchart TB
  subgraph INPUT["觀測資料"]
    direction LR
    XML@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEXi6OAaIyUnKyuL5/empJhRiJslPUfRzr7///9mZmYAAAD8++sAAAACBQZlZFsVFRNTU093dm2QjYJuamCF2vkAAABLd4cTJCtNTUZ6yud80/LQ0sZZlqw1WWaquLtxuNApJyNHaXQuNzosS1UBAQEiIR3a7PFjo7u4yMqO6/9LcX1rrMMHCgp6wtw7Y3Ln5tYAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAASJcV3AAAAMHRSTlP3/xH//f//7wEFAP7K+/r+9/r/+/+6///2///v///r///++/+G//7/7P///yr///n4LDrKAAABOklEQVR42u3V23KCMBAG4KRae4AlUkIwkZByFhB9/7dr1JkWNURse9GL/kBmL77JQFgIer0j6Fu4cMPzbC3YJcvVIBnA1oIDZxgEBv2FvTP8BEnmPkzEa9ggcqnHceJcaRt21hfahis9hi9Tb6NyNhA+T5y5qpwEwkmrcSo2pJiwztnymJRAcQvvV++nlBlxb+FBgnuw949/EwfozZi96aX4vv5GyfE6jJ/xfRMOIso7RftO1Wqmul71nHMaBWOY5oTjiMGOA4khpkJYsFCAoWaAY4AD5jbMGwb5bAckO81sxUJoJVKCIdK4bqgNUwmPsJBkAYciynPLAzZUslksGat3nVQyz6VoRrAHbcqYPhlr9XEs0hY8I56XmFwFl3Pf2BvI1BnoT7foPf+NcjmS0jVsbaMpfrZpTsEfAQNiGswWvgUAAAAASUVORK5CYII=", label: "UFOCapture XML", pos: "b", h: 32, w: 32, constraint: "on" }
    BMP@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEWm2fVdj7Pz//8KNl6c0O2n2/MvX4YCDXYADzpFdZoEYGDM/v8dSnIABjACI02GuNi7u/9///+n4fIFLld2qcogSnJfjq9SdJ9/f/8ABzNdjq96qtdyo8RMfKA0f7T/f39ibXlEc5aqqqpYiqsAEz6BrMYtXYIaQmh/AH8A//8AAACj1vMmVHtxpMYADTcAPz8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC32GCVAAAAMHRSTlOm+hbQ6GP5BYf0AlDtVJvoAwIZbPFlXSUCGLccuKUFAgZ1Ay7ATZa0AgEA/vn6bARxLet0AAABwklEQVR42rWV63ajIBRGBY4wEiIJamxubafTzgUhff+3G0QlrWJ1fsxeWSsmbD+PAsdEj3iP48cSvRIckVmxvUUo3MhYZvpIUARLr1jvJ7I2sEmn/EKp1hE5uZEpwohcxeRvCALSSmlb5IUmUdni8EdurpWgxphrbWblF/+TswqVh6y9xfIgZuUuG/Miu3ynmeNyMAuyPub05GV6WpSxKwMO17YMuVhG6+PKUMepNstyOxWedcnD0brkZ845e1oph4H/KzM+8P5Pyfrpa5lplgeWk/PMIlta90HkPCf/7mUCiDbQONxBvZBMrKhT7zZgfsZlXRx7uSSq6bGExmWCgpxCL4Odky3taz6lQ3Ij5+Syl2WWLMtDsitjfTJcFIzkl/maIbjQyx9aZ/f9Qw6T0lpdAwLbdqSzPnab+8Nzru4yFTTgOpDwGFJpPn7O0M53EkHYVKtxzY2ANNLstwRUt9AZr4KMMjjvdvueh/2Do+bPudzcz3zry5BtsBrFcl0QVGzvdH1DUATskbFPbyfGGPEdMYC6ZAE4UnHhrvcZL9PsNn1FbV+nN5380QWKYpNHtbtzVtjvbryJoibLKfH7ayV/AUEd39BYjvBCAAAAAElFTkSuQmCC", label: "BMP 影像", pos: "b", h: 32, w: 32, constraint: "on" }
    AVI@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEUAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALOy8QAAAAMHRSTlP9ASxrtc6MUAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAyb9QZAAABCElEQVR42u2V247FIAhFkev///E5rTeg1jGZp0lmPxlcRZSthfKzsA8gxo0BQBRnhGRGAozXxC3uH/cAUIIRpqSmdRGNMHhxyFtzO1jDFFgpEiMebusr99SWIjphG6u32ttSOmoXSFWgG9aE92QrKMHuECpcj4UTTH1bfapsMts4BAo1C5ZWEMPLMV8b603qJ0gOpgjjqHQ01XeQY7/yYhiNxMEJyS2WLdo7Lpa/Z3z6uZAyq3krEn8juDL/Xr+Bjday3bV6Kl+rAjt9abC5d93CUJOxLTr4FBbfhEP4NuI5fNX/D/9lWI+9IXToOunoCTz/cvn9SpLy+iKtEr+8SE8tXyRcq17oD7CWBavI9keUAAAAAElFTkSuQmCC", label: "AVI 影片（選用）", pos: "b", h: 32, w: 32, constraint: "on" }
    XML ~~~ BMP ~~~ AVI
  end
  subgraph PRE["雙路預框"]
    direction LR
    BOX("XML 軌跡＋邊距")
    YOLO@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEUAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALOy8QAAAAMHRSTlMC+Vlpm9IsrQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB6MxXHAAAA2ElEQVR42s2V4Q6DMAiEhSv0/d94LTqtQdR2bhk/LsZ8JRwWnKbRUFRlU7CphjCoajalbIoQZsOSVJVkMD8Dw8OPlMGcCAwW4hIk5RGUmA+zhuFxykFLdW6lL/c4XOqbsBY3KN5mjyVcOcUllvdYbKwmXWsXAPvvwXRo0h1nigt3BnEGD2bmVEPOYDGkHoHUoDOYDMEPDH6jG10Gm9bhsnVNGZo7uhHdZ3wyKTczN5c/grfL347VHlllG6uoZtW3jE73wJLpW19di/FvlvlQGTd/bV0/zat4Ac9tBFeBqdmYAAAAAElFTkSuQmCC", label: "YOLO 從 BMP 預測", pos: "b", h: 32, w: 32, constraint: "on" }
    IOU@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEUAAADQ3fL99vQ4h/7X4fKSufhWmfcA//+30vkAf/+bwPuox/hXmf3q6vJupvvs6vFjnv5Gjv9Vlv9AjP4AAP/Z4fH58fH///9/f/9nl/9Djf88i/6Htv8Aqv9Hjv81hv////+90PWArvmqqv9Vqv9BkP9Gkf9Bj/9VVf8/f/8zZv8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADMzco8AAAAMHRSTlMA+vj2+vwYAf4C/vz97/3b/SEi8wHc2wICCUPViQMZE1La7gMD1UjOAwQFAAAAAAB4Qt3RAAAB70lEQVR42tWVWXuzIBCFgRmskUWrxrbp9u1L//8P7AyLoLmItz0XeUReT44wjEJ8Uc13NzVn9vGIYYJm8dTc1IcI3ifx5xlu6veFQDHPT+CNrmXM1djbqZln4kdoFRYtSqnFrcOex0p7uCc0wjLr3CvlUGIe94z2qIcdjBjn+oRifDTc2MLIKPJcssViS9db2Gxtsdhy8C2sYWubHlV68CSNO/gsrZ383tZbawH8HnaOVxRr24X+B52GaQebyS00gRtbjoQatN3DIA2AwdXW2SGzzl7FkFJrye93jiwlpSeJRbyCp7xpIQGxreH3Ilbi9WpwDLApraVEaMAyy/vlEnwnGpAhBtXad0YVMkuQ4Qx84VSCxYP4psKmSLnERYgs7zij0oXNSfD/F8WZO6A4ZEtBTcqfbAtMh+oZ2dmxB1dC265VF21rZ45hfsS0Mm1Lto2ocqn4xcMvirHkAstFX9sqV6quCVnXiku2mNLywcG8zq+nMcA9Vig/VmxpwPDplXpBcC4ndGubjjJlfiP0fRzBONNmVWnJQKa7epjux3cx7bqJJyS5+u3MNAnQbdVUOgvhHPGPB9uVPtNRnxFpKbKMrWTqGXpHwb2rKzKdrgdFeiDny4GuGPX3IsTP5pje/h3s5Gs/P/CN2H0pvpQ+AdC/JLsEiVU/AAAAAElFTkSuQmCC", label: "IoU 分歧排序", pos: "b", h: 32, w: 32, constraint: "on" }
    BOX & YOLO --> IOU
  end
  subgraph REVIEW["人工審查與輸出"]
    direction LR
    UI@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEWcFe5cWftrM/RwJPglJf+rDO2RG+8YaP48TvtZPfihE+5/AL/GANldPPeqVf84U/0tWP8AAABLRfl/AP9VVf9MRvlpNPaVGe+wCet4K/OSGu6rAfv/AP+zB+tnNfZaPfiXHPd4O/01VP1nNfaGI/JoNfZ3K/OVGe+GIvGEJPJ3K/KXGfCVGO5cPPszVP15KvMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADx/xQhAAAAMHRSTlOiHqoVAlkmGV1W0AQXxQOiwwBqAgNVboyQai8HATFSaRAHa4tyNjWri1OJclENWVXGLrfgAAABoklEQVR42t3VW5ObIBiAYQQ1anbbYozE8wmjaBL//7/rBzE1MxV2Or3b9yYDPkNQnATRfwh9C5xna7kR5yr9eGflzFlzTSvnhQqhiwwhlKr28Il+BEoF6EmHgMmCFC79jYsLzYoic4rnRMpq+cF0OIO1nQtynBvE2BDU1B1dDXblqHCcWZXOM0gDzj6y7X4GMQbueNXg+jU6HY9HcuIjR0liwLV8AnPeyGB20WEX1QO9DeltHta5H02ixUxiVt8YTznn4AhNkngfp0/MhnpMhRDLsijcGzASo9jegTjWYjLQmnPBhX2CV5REthEjiXmy2E0k+woL5IoEv22jIvt4lHi6LtPUx6o7rarK2n90EoPEpLuWqgZwaFFrH2O64GWKt21o8XVqMCVwFnH55wbD0ISbDvYK2FaZ8B3TEvfl2za+wF1fdhUJVZYe953CHb7j+9k/Qys+aHBU4gqHr21EURi2Bx3uaF76PhzaK8/T409fff2a93j8bLWY+nAIb3lta2kw+dykB7WqX3vYppZ/3jYB+PHsAJf+98c82u3b/VsZ8G+92I+OLuqn6AAAAABJRU5ErkJggg==", label: "PySide6 · 對照與修框", pos: "b", h: 32, w: 32, constraint: "on" }
    DEC("W／E／S／Q 分流")
    CSV@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAArCAMAAAA0X5qLAAAAwFBMVEVLV7mUnNhRUaM2Qp87S8F/f/+qqqrZ2dk3Q6AkM6jn6PX29vY4VcYAAH8/P78vPJw4Qps5R7f39/cAAADDyfjk5vHV2PRXZMVoc8ouOp2+xflibLQsPLb8/PxJV8JGUa6QmNc5RaSyuOJ5hNClq93o6Og/P39cZbHl5edibsk4Rak2Q6qtstwAAP89TMQ5RqsAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABYR4oDAAAAMHRSTlPv/wT8ywIDFGDn5l8JAgR3Nv7+AP/+/////v/+/wf//P+V////ygT/FP+qNf8B/9MObjSpAAABlUlEQVR42r3U23KjMAwGYCfb8/Yk2bJd1zEu0G2TNMn7v93K0KYwwYHmov8NjOcbIWSDkJ9ZyMsbzOWvvEhG7O37K+azYLDHjaVp+KKx03BbdwK+O5fn8rKxLdaqF90svs+/K7e2weR61qlu5fVqdy06DyQ1UJnEw2LDeAfgn3EkVMCVnEsBAE9T8Iu8/wn+dzK+0UOhQUzOOXWQdnSHWLmhDON2Xw5z0gtu5psfTEP2K9c2kyWrs5fbLp55yGe7DasuNjCS38X+6+I/730ei6hKC2BKVQdRR4CqDllcNvchbZ0KiMErzOKAZCLGCsug0She1ZRtw6D2S/yYYbyOZGq0gOoY5n4ri7qAwkesApZHcXp/3RSsMBqM/ihOvbMuYIml5U7GcNKlD6jifgMyPesZFGCIl0i7r8nlp1GR9Q4tD5l0frt5zmBxxqNmaH2N6I6cDZX+6tbw94EUeHZY987GWw+HknQ6EZoUryyVst3KAB/TjyjnLUWM4hX8SZ1wPIziNTR6UoS8mkq3OzGXj6tp+Gz9H/VTka4POQ6VAAAAAElFTkSuQmCC", label: "決策紀錄 CSV", pos: "b", h: 32, w: 32, constraint: "on" }
    SET@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAMAAAApWqozAAAAwFBMVEWm2fVdj7Pz//8KNl6c0O2n2/MvX4YCDXYADzpFdZoEYGDM/v8dSnIABjACI02GuNi7u/9///+n4fIFLld2qcogSnJfjq9SdJ9/f/8ABzNdjq96qtdyo8RMfKA0f7T/f39ibXlEc5aqqqpYiqsAEz6BrMYtXYIaQmh/AH8A//8AAACj1vMmVHtxpMYADTcAPz8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC32GCVAAAAMHRSTlOm+hbQ6GP5BYf0AlDtVJvoAwIZbPFlXSUCGLccuKUFAgZ1Ay7ATZa0AgEA/vn6bARxLet0AAABwklEQVR42rWV63ajIBRGBY4wEiIJamxubafTzgUhff+3G0QlrWJ1fsxeWSsmbD+PAsdEj3iP48cSvRIckVmxvUUo3MhYZvpIUARLr1jvJ7I2sEmn/EKp1hE5uZEpwohcxeRvCALSSmlb5IUmUdni8EdurpWgxphrbWblF/+TswqVh6y9xfIgZuUuG/Miu3ynmeNyMAuyPub05GV6WpSxKwMO17YMuVhG6+PKUMepNstyOxWedcnD0brkZ845e1oph4H/KzM+8P5Pyfrpa5lplgeWk/PMIlta90HkPCf/7mUCiDbQONxBvZBMrKhT7zZgfsZlXRx7uSSq6bGExmWCgpxCL4Odky3taz6lQ3Ij5+Syl2WWLMtDsitjfTJcFIzkl/maIbjQyx9aZ/f9Qw6T0lpdAwLbdqSzPnab+8Nzru4yFTTgOpDwGFJpPn7O0M53EkHYVKtxzY2ANNLstwRUt9AZr4KMMjjvdvueh/2Do+bPudzcz3zry5BtsBrFcl0QVGzvdH1DUATskbFPbyfGGPEdMYC6ZAE4UnHhrvcZL9PsNn1FbV+nN5380QWKYpNHtbtzVtjvbryJoibLKfH7ayV/AUEd39BYjvBCAAAAAElFTkSuQmCC", label: "YOLO 資料集", pos: "b", h: 32, w: 32, constraint: "on" }
    UI --> DEC --> CSV & SET
  end
  subgraph ITERATE["下一輪標註"]
    direction LR
    TUNE("用重畫結果校準 XML 邊距")
    TRAIN("由匯出資料訓練新 YOLO 權重")
    TUNE ~~~ TRAIN
  end
  INPUT --> PRE
  PRE -->|分歧樣本優先；可對照 AVI| REVIEW
  REVIEW -.-> ITERATE
  style INPUT fill:#eef5ff,stroke:#a7bfe4,color:#243b57
  style PRE fill:#ecf6ef,stroke:#9bbba8,color:#243b57
  style REVIEW fill:#fff4e8,stroke:#d8bda0,color:#243b57
  style ITERATE fill:#f3f6fa,stroke:#abbcd0,color:#243b57
  %% 圖示以小尺寸 PNG 內嵌，供 GitHub Mermaid 的圖片政策使用。
```

Flaticon 圖示作者 · [rizal2109](https://www.flaticon.com/free-icon/xml-file_8613672) · [pictranoosa](https://www.flaticon.com/free-icon/file-and-folder_12270986) · [Freepik](https://www.flaticon.com/free-icon/video-camera_309531) · [Sympnoiaicon](https://www.flaticon.com/free-icon/artificial-intelligence-chip_16706306) · [Smashicons](https://www.flaticon.com/free-icon/analytics_668946) · [verry purnomo](https://www.flaticon.com/free-icon/checklist_5527591) · [Steven Edward Simanjuntak](https://www.flaticon.com/free-icon/csv-file-format_15267097)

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
