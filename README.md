---
title: 桃園市 YouBike 即時站點狀況
emoji: 🚲
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# 桃園市 YouBike 2.0 即時站點狀況

本 App 使用桃園市 YouBike 2.0 站點與即時資料，查看各站營運狀態、可借車數及可還空位，並以地圖和圖表呈現目前狀況。

## 網站功能

- **站點地圖**：以 OpenStreetMap 為底圖顯示桃園 YouBike 站點。標記以顏色、形狀及文字區分空車、滿站、正常、暫停營運；點選標記可查看站點代碼、站名、狀態、可借車、可還空位、車柱容量及該站的 `UpdateTime`。
- **即時摘要**：顯示站點總數、空車站數、空車比例及滿站數。空車比例的分母是 `ServiceStatus = 1` 的營運站點數，不包含暫停營運站。
- **圖表**：呈現各站狀態數量、可借車數最多的 15 個站，以及空車站占營運站點的比例。
- **資料時間提示**：進入頁面時會顯示資料來源、TDX `UpdateTime`、下次更新時間及更新失敗原因；可用「查看資料時間」再次開啟。
- **呼叫次數**：頁尾顯示本伺服器啟動後的資料 API 呼叫累計，該計數由同一伺服器程序的所有使用者共用。
- **預計點數**:每小時呼叫次數：60 ÷ 10 = 6 次
每日呼叫次數：6 × 8 = 48 次
每月呼叫次數：48 × 30 = 1,440 次
每月資料量：
16.5 × 1,440 = 23,760 KB = 23.203125 MB
每月點數 = 每月次數 ÷ 1,500 ＋ 每月資料量（MB）÷ 150
= 1,440 ÷ 1,500 ＋ 23.203125 ÷ 150
= 0.96 ＋ 0.1546875
= 1.1146875 點


頁面支援手機窄螢幕；資料讀取會跟著開啟中的頁面檢查快取，不會在無人瀏覽時由伺服器背景輪詢。

## 資料

| 項目 | 內容 |
|---|---|
| 即時來源 | 交通部 TDX 運輸資料流通服務平台，YouBike 2.0 桃園市即時資料（Availability） |
| 站點來源 | TDX YouBike 2.0 桃園市站點資料（Station），包含站名、座標、站點代碼及車柱容量 |
| 即時欄位 | `ServiceStatus`、`AvailableRentBikes`、`AvailableReturnBikes`、`UpdateTime` |
| 開發快照 | `data/snapshot/availability_Taoyuan.json.gz`、`data/snapshot/station_Taoyuan.json.gz` |
| 底圖 | OpenStreetMap；地圖上標示底圖來源 |

TDX 即時時間以 API 回傳的 `UpdateTime` 顯示，不以本機抓取時間代替。`StationUID` 用來合併站點資料與即時資料。

### 狀態判讀

- `ServiceStatus` 不等於 `1`：暫停營運。
- 營運中且可借車數為 `0`：空車。
- 營運中且可還空位為 `0`：滿站。
- 其他營運中站點：正常。

## 更新與快取

- 台北時間 **07:00–10:00**、**16:00–21:00** 為即時資料更新時段；Availability 資料快取至少 10 分鐘才會再次呼叫 TDX。
- Station 站點資料快取 24 小時。頁面開啟時每分鐘重新讀取共用快取；只有快取到期且在更新時段內，才可能呼叫即時 API。
- 快取在單一伺服器程序內全站共用；伺服器重啟後，記憶體快取與頁尾呼叫次數會重設。
- API 更新失敗時保留最後成功資料，並在頁面標示資料時間與失敗原因；若尚無成功資料則使用本機快照。

## 執行模式

### 快照模式（開發建議）

未設定 `TDX_MODE=live` 時，App 讀取 `data/snapshot/` 的桃園快照，不呼叫 TDX，也不消耗即時 API 額度。此時頁面會標示快照內的 TDX `UpdateTime`。

### 即時模式

即時模式需要 TDX 用戶端金鑰，並且只會在上述更新時段更新資料。請將 `TDX_CLIENT_ID`、`TDX_CLIENT_SECRET` 設為 Codespaces Secrets 或 Render Environment Variables，不要寫入程式碼或提交到 Git。

在已安全載入兩個金鑰的終端機啟動：

```bash
TDX_MODE=live solara run app.py --no-open
```

## 在 Codespaces 執行

1. 在 repo 頁面按 **Code → Codespaces → Create codespace on main**。
2. 等環境建好（第一次約 2–3 分鐘，會自動安裝 `requirements.txt` 的套件）。
3. 在終端機輸入：

   ```bash
   solara run app.py --no-open
   ```

4. 右下角出現提示時，按 **Open in Browser**；或到「連接埠」分頁，開啟 8765 埠。

## 修改之後

```bash
git status          # 哪些檔案被改了？
git diff            # 改了哪幾行？
git add app.py      # 只加入你確認過的檔案
git commit -m "說明你改了什麼"
git push
```

**agent 改完之後，一定先看 `git diff` 再 commit。**

## 授權

- **程式碼**（`app.py`、`tdx.py`、`Dockerfile` 等）：MIT License，見 [`LICENSE`](LICENSE)。
- **資料與底圖**：TDX 站點／即時資料及 OpenStreetMap 底圖各自適用其來源平台的使用條款，不屬於本專案程式碼的 MIT 授權；使用或散布時請遵循來源平台規範。
