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
    XML@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAFaElEQVR4nO2bTWgcZRzGn6lUUUxMMUZBUBCUemrao7a6Qa3QHrKpBz8upigeTNoqKClYsWKFBjw0berBD1I9+HFJt4f0UJXs0uqxbU4WBUFB1BrpuiuKio7PM91ZZ2d3Nu/MzmR3Z/uD2fnP7MzOvM/7/8ruxEKPc0UALpG4ZNsDf5cxagNZfsgAbC4WhvlW8tg4z2sVee0ir51b24cT6yyryHdCw/PDsVyys/8Ce2hm0Fnk1wAzg/1WjrYxxgL8XLYzto1XaGbQ2eQtC6/e1GflYYCRABdL9hxX4+gmLBwa6rOep9WUpgJU4vw4zQy6kzzzw1iz/BAogDP4EhZ5xDA3uxcmzLX9GAkSIVAAuv0iVxmkg/xQvzXCdR0Wlzo4+DmuxpEmLMwwJzxHq4Y6ASrZfpFm6mB1GPFXhzoBOPsafAbppC4ULC5VKk2Osn5qWQOMeZulGgE4+3kA93NJLTZw4uZ+K0vToSqAU/bKuEQz9bA3WOeWxaoAnP1xAHNceoGdzAXHQKoC/FSyc9wYpZl6bE8YcMyXoQfkkfL491CgB2RA/hfgV/sct4ZptoXf/vgLB975FPdtugPb7l3PPQnC9njoBmsjLQ65Aj3A5qptzHxwGh9/skQL+GJukq/JQg9wxu68iHYL8MiL7+OH5RI2rr8VR6fGuCdZOkqAH38pY8cL79HiV01PbMGjD22glSyrIsDhD8/go1Pnse/pB5vGtVxfISDm33gSt9zYV9332NZh7H58M9+Jl8QFeP3dz7Bw5ktawBYmtuld22g1ZmL6OM5d+N4ZuAQQU0dO4vTZb2gB2zffjZeeeoBWfCQmgLL55PQ8vvp2mVvAnbcN4ujeHbj+2qu5VY+O3/rsW7TguL5CQCgspg4v4OvvLn/OXbcPYnYq+HPCkogAuum9RxaMBy9Ofn7BKX9ilslvE5Ogi8SZODhfI8LBXdsdT2mV2AXQTU7Slcu//8ktODGv2F8JDV4iSKRTbz7DPfW4x4i+665xhJK4rRCrAIrVA4x5d/BeV16Jhyfeds5bSTAlRCVGIRH2MScot0QlNgE0M5ohFw1CgzHhLBOfvEaYnNfKtfzEIoBb5oRc+GXeUJhZ8c6q3F+fsRLyttcogvKDiFomWxbAW+Z040p2YeMyavenfKPk6IoQpUy2JIDcUO4oNOjp3eEzsypGK92fzveWSYWCQsKU2ASIWprk+goBoeYn7PkSwFtyJaCENKUlAYRXBGXlsKWpUfdnimZdyVPVQ4SdfdGyAEIzqJkUEsG0NCl2G3V/JigJRi25XmIRQMgL5A0umgnNSDO858hzvN1fM7znCZNrBRGbAEKzEqY0aRAajKqHyp8JrZZcP7EKIBSXpqXJtPtziaPk+oldAKHM7C1NqhD+v+DCdH8S0/+XZZSS24hEBBC6aXlCkAjexCn3d/f7kZjeMqfBa+aDjg9LYgK4uHEuFKvuFyKm3Z/3CxF5ibwlThIXQLizrZvXIDSrpt2fxJOIOkbHxs2qCOBHYkgUoeYnjliOSlsEaKX7i5u2CHDPzlm+Ru/e4qSRAOoygoMyBhTXBSY2NTFxZfOILFGAYa5rBMijl38cvfLzeK8/INHzj8gIekEeKc8Dtsf9RY0APf+YnEi5FxQY+xl4qBOg5x+VFRfL9iEGyx6a6cH0YWmXlIVCneu7BApQKYt5JNwerwJLLHsZt+z5CRRAVETI0exWTyhw8NmgwYumArh0ZU4IiHk/RgKISnXYj873hgKz/X5/tg/CWAAXNUv/AOM8cZSbHYPNDu8q4Ji3yTGB44hGJT9keeEsP2SAu7Rs4LIaLHEp8tpFXlv/OptrFufN4Pm9Tc8L8B/kthhu0Vi/7QAAAABJRU5ErkJggg==", label: "UFOCapture XML", pos: "b", h: 32, w: 32, constraint: "on" }
    BMP@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAEMUlEQVR4nO2bO2wTSRjH/8uJk+44+4IwOU53OqSTQKGKSUGViI14FCAUh4ZAZYhEAYKAhERBwaOjQBAQFAgUaHg0xAiRAoqsCRQ0QCoQBRIF4i2MzUMCwfD/lt2wiWMz6zh+rPcnzc43a69n5z/fNzOaXRtocEIBmErijVJNn3PoUkCCP9IExWQgzo+mH4V7rCvDujOsOzUzgsuzDSPDT3zD6/3xKqsSX4E+miZqC2sG0B+LGina2mgL8DKnTKWwl6aJ2sYyDOyfGzEsaKAlwIusGmCWRD1h4EhzxNhJqyhFBXDifJCmifrE4vjQXWx8KCiA3fgshvmNOIv1CwfMmVF0FhKhoAB0+2FmJoKB1Rw1OpnnYTDlwcYPMEsiSBjo55iwg9Y48gRwRvthmoGDs0PnxNkhTwD2vjTeRDDJCwWDaQxnkSOjfmCZAXR7F0vjBGDvWwCWMgUWBVz+K2okaNqMCWBPezm8oRl4uDaY7U6LYwKw95MABpgagY0cC86AjAnwPKtSLHTRDDzKEwZs83foARZ8xv/QrQcYunkfdx48YWly/o5Fsaq9BetWxvHHb7/yTE2QpgeYID8EeKvushSnqUX/uRFcvD5KSw8RYk/vMrS1/MNSleHyuPlPYzEtNtmBHqCYaTFy5xF2HxuiBcybE8HqjkW0Jke84y6Ty+r2RZgXi9CaOm0t/2LBf7GSPIseYLfdPgh+BHB7Xyq+dChp58WQ754evI13Hz+xVF4Wzo9hz6blthB+mJIAWw8O2r26mO58fHc3z/ycZ69zOEURbtB7yi2EhNfZAz0/7QgvFReg3IiIVzkAizcKvYkl6O1aQkuPuhfAZe2us7Z3dbT9j4PbVvGMHoERoNR7KYsAC+fPRd/6Dp6pHv3nR/Dw8cvKCrBm5wBeZ97Tqh3mNM3ClcMbaekRCjAVAbwhsL2nnWeqx9ELNysfAq4AfiudDkq9l1CAUIBQALvt9kEIBQgFCAUIBWCmRamVTgel3ksoQChAKIDddvsghAKEAugLIBuRstUtXDux2ddubDmRjdGVW07SAtataEXfBv3dqSkJ4H0wIlvSS7khOev3yorw/sMnpHkfT19lWYK9ISobo7pMJsA9Zq1MWni9oNr47X0ySgHizMcJYKGEh6OyNy8xWA0k7nvYeD8975D/cPR5+HhcJdHIL0g0/CsyAr3Ags9xoN5QHvcXxgnQ8K/JCQH3gjRj34SHPAEa/lVZ4UVOHWGw9NEMDrovS7sELBTyXN+loADOtGjBx/K4RhnltGe6095ECgogOCKkaNarJ6TZ+EShxgtFBXCpyzGhQMxPREsAwZkd9qH2vSHN0X7fxNG+ENoCuMhi6QuQ5IVdLNYMiiu8X4Az3kWODmxHaTjjQ4IVJ/gjTTwlqZWpEshGRIZ1Z1i3/HU2VSzOi8HrG5uGF+AbnlWmX8ohziQAAAAASUVORK5CYII=", label: "BMP 影像", pos: "b", h: 32, w: 32, constraint: "on" }
    AVI@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAEwklEQVR4nO2bT2wUVRzHv4NBo2HXEtv6L+oJ462LB7xonCaKBw/damKrB6k28SKhGk1q4r+SQCKJia2oJ2vLQfEk20M5mJrOCnrgQOlJkMREDf7BNay7KgECj+9v2Flmd5nhdWYoOzP7Sd6838x25733fb/3e+/NTg2knI4ATIE4pVTXuSoGFJDnTbqgmAzk+NG1R+EIyyqz7DLLLqzNYG69YZT5yYrh91dGqaLyF4AxmibaC2sNMNWdNQq0tdEW4K+qMpXCuzRNtDeWYWB7T8awoIGWACcraobZCOKEgcnejPEqLV98BaiN8300TcQTi/Fh0C8+eApgN76CRf5FjqfxhQFzbRb9XiJ4CkC3X2RmIhlYvVmjn3kLBlMLbPwMsxEkCQNTjAmv0GqgRYBatF+kmTg4O/Q3zw4tArD3pfEmkknLUDCY6tQWORL1E8saYNC9WGoQgL1vAXiUKbEoYO72rJGnaVMXwJ72qjhFM/FwbbDemRbrArD3RwDMMKWBFxgLZkHqAvxZUQWeDNBMPMo1DNjmS9ADLCR8/Lso0gNMkMsC/KOWeJajmXy4PO691dhIi02uQQ9QzFIDPcBuu30QwgqwdOw3HoOx7uYbseHeblqrRyQCHP+lhJ2fLeDHn0s8C89ofhNGBzbRuvaEFuDA4Z8wvns/rWi5/75uzE4M0/JHyp/cexC/lyoY3pzDtmcf5lV9Qgnw7+mzePr1Paj+fwZ33JbB0BM5bLgnuAv/x/sU2aD93x3lmb8nSNlTXxzA/MEfeHaZsecewdDjfbT0CCXA9NwhTBcO0QK+en+LLUIU7Ph0oS7C9zNbeWzk8NET2Dn9jd3rgsSOdbfchD/+rmLjA3fj4/FBXtUjlABORSVw7dk+zCvRIG7tDKtmYd2iC9LgXduexPiH81iiMHK+agK8vGtfoEKvhvTwVt5b+Ij3fZD3l959Y/d8PdBKr48OPlR396B1iYUAd/VkseWdL+1YI4jHvTX6mJ07BK1LLAQ4/mvJDniC9LgEumaC1iUWAiwdO1Ef91cKikLQunQE6AjQEcBuu30QOgJ0BGg/AdzToNeGJ2hdYiGALISef3uvvQESZKf45ospWgg5S2FZ78uzByHDzY/sFp/hwkgIWpdQAjibIekRnb27LivZDIk4712vzZC7Ms0VDYMjrGx4vv7kJV5pRDxE/ka8QhBvkO2wbI9XVQAZk0+9Nmvnd3ZnMbS5j+Oyh58Ew3kg4jzkEBf3eyAy+fm3tlBuZJ8g+wVdQgkguN01SiTA6TxjkPI/4Awh3iANFwFWQmgBBAlMO6YX7Dws4vbyaM2r56MmEgHcyPgMikx3UcURXSIXIG5cSYAjzPSjSLxZpgA55g0CWEjzj6Odn8fT/oJE6l+REegFFhIeB5TL/YUGAVL/mpyQcC8ocuybcNEiQOpflRVOVtUkB8sYzeSg+7K0Q8KGQovrO3gKUJsWLcR/ebzMac90pr1mPAUQaiIUaMbVE4psfN6r8YKvAA6xjAkeY74ZLQGE2uwwgfb3hiKj/URztPdCWwAHWSydB0b4xQGetg2KK7wbgFn3IkcHtiMYtfiQZ8F53qSLlyT1Ma0Gy0xlll1m2fKvswW/ce4Hv59uUi/ARYcAP27Zq5nDAAAAAElFTkSuQmCC", label: "AVI 影片（選用）", pos: "b", h: 32, w: 32, constraint: "on" }
    XML ~~~ BMP ~~~ AVI
  end
  subgraph PRE["雙路預框"]
    direction LR
    BOX("XML 軌跡＋邊距")
    YOLO@{ img: "data:image/png;base64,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", label: "YOLO 從 BMP 預測", pos: "b", h: 32, w: 32, constraint: "on" }
    IOU@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAFEklEQVR4nO2aS2wbVRSGzw1CtuOkcrohjxWwaSKqpBIPUSh1iFQkWMQtS0Qa1BWNqgJi0UUQRe2CBSqtaMqqahoES3A2SFRK41IojyI1iKrJBrohj26IIXbsCJHL/48z7tiO3RnXST2T+aRjnzuOHJ9vZu69M3OVbHF8AYiqWNQ68m823b+qdUyUioiWCL6tBx9tPFqm8L+SonWyQan4w8HweItSSXziGMcC7qykY3pVH0UalfoioRrUmUcC4Thy29gWMJ9ZiipR7yONSn2T0KI/aAs1J8QGtgTcyaQuaJFBcRNaTrc2Nr2NrCIVBfA8X8mmv0IaFXeSCATD+yv1D2UFGMVn0pP4ix403Qs6zEAo3FtOQlkBC5nUJN6i4g0SraGmXryXoBAluPKcvxdazqBPeAtZASUC1nr7SaSeA6NDb/HoUCLAY4d+MSWngkLkWZvksNf3LJgs7bdOlgoE4PBP4PDfi7SmfHbtO5mY/g1Zjs62Djnct0+aA0G0Nhmtx1sbm2PIDPICjGEvm15EWlMmpm/Kkc9HpZiB3Xvk2Mv9yDYfzA1azGExL2A+kxpE4wLSmjJy+ZIR5KlHH5OZ+TlZymaN/OKhw9i6+WiRN9pCTaMCUHOOheWlOK7qar5LWDyD3Dr5kRw8f06u3/7jgQqwngZ5ARt1/rN4BqkXARgOr2A4jArIC1hYTt1AqwdpTWHxDFIvAmBgCpOiXchQ8hoY/zXeag6LZ5D7EbC0kpXLt27Kn8m/0BLZFmiUvq4uaY9sR8s5mA8YtRsvpN4FHPliVCYgwMq2YEh+HD6BzDmuE9A1/C5eS7l46E181+PInOFaAUMv7pOnUfDB85+i5QvAd/gC8F2+AGTO8AX4AupIACc55yYuyfT8LFo5+jp3yuu7n0eWw9MCPvx6XMauXUVWyCevDULEE8g8LsDc1hwMyo62diMnLJZBtoQAc5u1WAaxbvMFoGBfgC+gjgTMLMxJCvf5SHskgrh7jc7iGcSTAl49+7FML9wdv4n1ji+LZxDPCeCeP3D2FLJCrDcqWDyDeE7A9du/53/IsVf6ZWZuVuI3fkErVyxh8QzCbcXFkuJt1mIZxLqtLgXwh/yMtrVYwjaDcFtxsaR4m7VYBrFu8wWgYOv/9QWg7RRfgC/AF2DUbrwQPBqbQqsbqW1cK0DLr3g0ZjwGzAuo5uGoWwWUeTjq/PG4WwWUeTzufIGEVUBna4f8nV2WueQiWrliCYtnEP5w3vcrXiBhCuAUmneEKJKwWAYxBXS0bDfuHHGhBalGgF5vgUQ1S2R4M/OZE8PICmERXw69g0xsLZGxc0/wwMipfNFWfnrvpOO1RusukSHV9AMskPP/fzLLaGEP4VJ44LkXZEdrO1o5xn64iie7hYukhvpeyv9wihyZ+MY4Okz6unbKwLN7kOXghdfY99/KrPl4PNQosV1P5gXZxnL4kwIBW36ZHKnmKHAL1t7fZD0BUQiYROo5IKAXAhJioUQAwaToND45itQ72F0sbYIjIYEjYS9S14M9fwV7PirrUFaAMSxm0gn8RTea7gXT3kAoHDWHvWLKCiCUkM2m4m49Erjng8GmWLniSUUBJq7sE8qc88XYEkDQJ0RF5Hi9Hw3c63g7jnM+ITZQCEcYk6X/VgedXjhtOJjhqYcaRq2THDs4FmCS6x/SMaV1TCuJKK0i+LZufLTxoGPTSieVlqRWKh4MhuOVzvNKVC3AK2x5Af8DCC5fjC9ApngAAAAASUVORK5CYII=", label: "IoU 分歧排序", pos: "b", h: 32, w: 32, constraint: "on" }
    BOX & YOLO --> IOU
  end
  subgraph REVIEW["人工審查與輸出"]
    direction LR
    UI@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAE00lEQVR4nO2bQWzbVBjH/74wwVLUCS4ItsMkkHaauYBAdHNFdwCEmo0xBKdkBw5IbYfgwIqAAaLjMKSWShyQIL2BJigpCHZYJVyGQONA09O0gnYgrUAasGlJQdsl+39unDqN7diu7TlOftLn91nt+vX9/N7zc+Mp6HJ6AhiBqNWu9GNtbZhJlqf99VAZcVBiXDVCUYrYvn1OUXbIuW98C6hd+yPLomNMNSQLnRdjSrlzV5G5ZzwLqFXKGoC3GBqSjQ7gbaVvpw4PKIy28KoXeNVz6Chqk0rfrpeZuOIqwJjn1epXTDV0JjoymYNu64OjgHrnv2eqMjqZEiUMOklwFlApS+c1pAOda8Ig2xYURgudOefbMkUJx9g20SKAV14DIFc/jQxSgg4LCqMJCpDOa0gnLVNBYTTg0JdNjqz66aVWO2jdLDULqJR1APsZaWaOoyDL1qAhoH7bu8I0/WQyO8zb4oaA6kqOFgpMt8TqconH6Lj3AZXHLaIoeSVz3wzIhoBKuchmmOGbG/9XcbYwgUulH3gWPbvVfTiQH8dtt2d4FojGNLAK0BFg/kvnZ44fxvX/qjyLj213ZJA7+UVQCQsUoIFYBSyyURm++Paj8caV360OQB06wiw6Vi4u4pdvPmUm9fbhqZcmmPmmRAEPsm0SUGPjm+kXH+NRfpkB/jInmUXPudMfojR/mhkw8vGPPPqHAoy+GwchiIDV5UXMnhphBhx6dZoLlCE1csKo2xPQE9ATYPTdOAhJE1D59y9c+OkM1MefbbnVhVE30QJkbzF7ahSXy8u2d5cw6iZawOwHo1i9+Csz4KGnj+JhhpUw6iZWwPzMBIf+d8yAPY8+iaHcOLNmwqibSAGyuZFNjnD3zvvxDH/m5vkvhFE3cQIulc5xW32cGdB31z144c2CbeeFMOomSsDf5d8470eMByrptFx5GQFOhFE3MQJkxf/snTyu/fMnz2Cs+LLyuxFG3VgEmHN64Mio41Pi5+8eNW53gtv3WWlX1wuxCJA5LXNbGMq/jj2PPMFsAy8rvh3t6nohFgEyt7/k12WYC1YJ5/lMbz7Xy3x//o0CM2+0q+uFWAQIVgnyV5xDr0zj8srvmC+8x6+ud14WPVn8vOKlbjtiEyBYv08kCF5XfDusP8+trhuxChAu/HymcdVN2v0bJ/zUdSJ2AYJVgnU98IvfunbcEgGCSNjGod/uXu9GkLqbuWUCwiCMuj0BPQE9AUbfjYMQRIBgfjBi95ebqJDnC3nOEML8YKTEZi/DF9b9vjr03JZWdy/I1T//9SfMtvRp1BIFqGybBOgI+OFo4bXDRhsnsovMvx/uh6NFNsMM30jnz3KDY46EqJErf4AbqYCdF+YoIMvWIiC0FyQWeYyOIAteC7YvSHT7KzICp4GOAOtAh9EY/kKzgG5/TU5I+ShorP4mdgI0dPOrsgIlTLIZY6SJKXb+GNsmbAUIlKAjPVNhgZ3XYIOzgPXboo4A2+OEscTbnmbe9jbjKECoSygy3c/oRBbY+axT5wVXASacDpNsxhidhO2c34wnAQIlaABOIPmjYYFxgp3X4QGF4Yv6ZimHgA9OETLHOTtj3eR4wbcAE2N9WFvLMsnytL8eexlxsMS4asT6f50tus1zNwILSAtdL+AmvzY+brcGBN0AAAAASUVORK5CYII=", label: "PySide6 · 對照與修框", pos: "b", h: 32, w: 32, constraint: "on" }
    DEC("W／E／S／Q 分流")
    CSV@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAEsUlEQVR4nO2bTWwUZRjH/3NQot02RSHBQDkYxXBimxiNJMg09gAi6dYDetFsuZBIZGviQbiIMdqLh279SPRAuSn4tQ1+JZo4bRMTvLA9acRwYDGQtAphu5rKYfk/093tTHdnuvOxb2en+0se3ufdbPvm/c37vvPsdtCwwekIYPiiXL7Zi1JpiEmK3d5KJBkqyDNumaFpOXR1TWnaZul7xrOA8u2rKQ6aYaojWhi8GFmtZ2eOedM0LaBcLOgA3mToiDYGgLe07j4DTaAx1oRXfZJXPY22ojyude98jYkrrgLMfb64+DVTHe2JgURi2O18cBRQmfzPTJOMdiZPCQNOEpwFFAsyeR3xwOCZMMC2Do1RR3vu+TXJUsIoWxt1AnjldQBy9ePIACUYsKAxbFCATF5HPKnbChqjBpe+FDly6seXcnnYWizZBRQLBoD9jDgzxVWQYmtSE1C57d1kGpiFwmUsXPsTt/++wZ4zPQ9uw/bH+tH9wDb2FJJIbK7eFlcELF5L08IkU9/8/98iLl6YRP6nc+w1z+MHX8JTw8eYKULTRrTEjrMgKwKKhRybIYZvvv3oFK7kZ5h5Z/feZzGYPsVMCbVtYBVgIMD+v5KfpYCTzFg6Dh4xw21p//XHJXz13qvMVlAoYZoCdBCrgEtskgxfzJ6f4NI/j3vvS+BY9ge+4o5VwD2bunBnqcRMmYQ8BfSztQkos/GNTEYmtX1XP55//X2+4o68V35GeOblNzD7+QfmGSKokEAB5tzNf4T1FCDv38SV8yX7qiREToD8nNw+VUmIpABBlYTIChBUSIi0AKHVEiIvQGilhHUXIJP79O0RZiw+Bl/Ak4dHzBpiNfI+qwQpsPYdOcEsGOsuQPg4c6A2MS/I75dxghAJAVI+/zj5jmcJYayCSAgQiv/cwPzVy5jnUl+L33/5nh+xr3seoxGREeCFMMfoCOgIUCRA9vjMZxNY8njQyYejp188YftOwWkMPygTcPHCGfzK8MMTh4+yPjjKbBmnMfygTMDyCshi6V+PK+B+WQGZ9l8BYRLmGB0BHQGKBEiZ+xsrOD93gd17D8L6AclpDD8oEyDfFMs3xn6Qel/q/ipOY/hBmQB57ZsPT5orwQty5Z87Pmb+vipOY/hBmYAwCXOMjoCOgHoBeTZ7GL6Qg04OPKng0mNfmHs4bD4ZPWBWlHIwygEZgDkKSLK1CTAQ0h9Ht/btwqHj79rK2CDIATpzboK30+/YAw69MoaHk/uY+abhH0dzbIYYvhEBIqKVyMRFQECmKCDF1iIgtAckzphboRXI0pdPh4G3V8MHJEJ+RGZeHpFZuM5ecHq2PIStOx7Blr5H2QuBRo/ICNwGBgKcA21CbfkLdgEb/TE5IearoHb6V2kkQMdGflRWoIRxNhlGnMhy8qNsbTQUIFCCgfhshWlOXkcDnAUs3xYNBCiPI8Icb3t69ba3GkcBQkVCjul+RjsyzcmnnCYvuAqowu0wzibDaCca7vnVNCVAoAQdwGlEfzVMM05z8gaaQGN4olIspRHwg1MLmOKePWstcprBs4Aq5vlQKqWYpNjtrcQehgrmGLfMWP6vszm3fe6GbwFxYcMLuAsgDl9ueldv8AAAAABJRU5ErkJggg==", label: "決策紀錄 CSV", pos: "b", h: 32, w: 32, constraint: "on" }
    SET@{ img: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAEMUlEQVR4nO2bO2wTSRjH/8uJk+44+4IwOU53OqSTQKGKSUGViI14FCAUh4ZAZYhEAYKAhERBwaOjQBAQFAgUaHg0xAiRAoqsCRQ0QCoQBRIF4i2MzUMCwfD/lt2wiWMz6zh+rPcnzc43a69n5z/fNzOaXRtocEIBmErijVJNn3PoUkCCP9IExWQgzo+mH4V7rCvDujOsOzUzgsuzDSPDT3zD6/3xKqsSX4E+miZqC2sG0B+LGina2mgL8DKnTKWwl6aJ2sYyDOyfGzEsaKAlwIusGmCWRD1h4EhzxNhJqyhFBXDifJCmifrE4vjQXWx8KCiA3fgshvmNOIv1CwfMmVF0FhKhoAB0+2FmJoKB1Rw1OpnnYTDlwcYPMEsiSBjo55iwg9Y48gRwRvthmoGDs0PnxNkhTwD2vjTeRDDJCwWDaQxnkSOjfmCZAXR7F0vjBGDvWwCWMgUWBVz+K2okaNqMCWBPezm8oRl4uDaY7U6LYwKw95MABpgagY0cC86AjAnwPKtSLHTRDDzKEwZs83foARZ8xv/QrQcYunkfdx48YWly/o5Fsaq9BetWxvHHb7/yTE2QpgeYID8EeKvushSnqUX/uRFcvD5KSw8RYk/vMrS1/MNSleHyuPlPYzEtNtmBHqCYaTFy5xF2HxuiBcybE8HqjkW0Jke84y6Ty+r2RZgXi9CaOm0t/2LBf7GSPIseYLfdPgh+BHB7Xyq+dChp58WQ754evI13Hz+xVF4Wzo9hz6blthB+mJIAWw8O2r26mO58fHc3z/ycZ69zOEURbtB7yi2EhNfZAz0/7QgvFReg3IiIVzkAizcKvYkl6O1aQkuPuhfAZe2us7Z3dbT9j4PbVvGMHoERoNR7KYsAC+fPRd/6Dp6pHv3nR/Dw8cvKCrBm5wBeZ97Tqh3mNM3ClcMbaekRCjAVAbwhsL2nnWeqx9ELNysfAq4AfiudDkq9l1CAUIBQALvt9kEIBQgFCAUIBWCmRamVTgel3ksoQChAKIDddvsghAKEAugLIBuRstUtXDux2ddubDmRjdGVW07SAtataEXfBv3dqSkJ4H0wIlvSS7khOev3yorw/sMnpHkfT19lWYK9ISobo7pMJsA9Zq1MWni9oNr47X0ySgHizMcJYKGEh6OyNy8xWA0k7nvYeD8975D/cPR5+HhcJdHIL0g0/CsyAr3Ags9xoN5QHvcXxgnQ8K/JCQH3gjRj34SHPAEa/lVZ4UVOHWGw9NEMDrovS7sELBTyXN+loADOtGjBx/K4RhnltGe6095ECgogOCKkaNarJ6TZ+EShxgtFBXCpyzGhQMxPREsAwZkd9qH2vSHN0X7fxNG+ENoCuMhi6QuQ5IVdLNYMiiu8X4Az3kWODmxHaTjjQ4IVJ/gjTTwlqZWpEshGRIZ1Z1i3/HU2VSzOi8HrG5uGF+AbnlWmX8ohziQAAAAASUVORK5CYII=", label: "YOLO 資料集", pos: "b", h: 32, w: 32, constraint: "on" }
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
  %% Ionicons · 內嵌 PNG 讓 GitHub 的 Mermaid 檢視器載入圖示。
```

架構圖示採用 [Ionicons](https://ionic.io/ionicons)（[MIT 授權](docs/IONICONS-LICENSE.txt)）。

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
