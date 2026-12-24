# Pocket Studio TW

Windows 電腦直接無線連 DJI Osmo Pocket 3，不靠手機：即時監看、相機控制、相簿瀏覽與下載。繁體中文介面，一鍵連線。

目前狀態：開發中，連線方式為 station-first——相機連上家用 Wi-Fi 或這台電腦開的熱點，電腦在同一個網路自動找到相機；電腦不會加入相機自己的 Wi-Fi。這個 repo 只放建置 workflow 與我們的新增模組骨架；GitHub Actions 在 Windows runner 上 clone 上游專案、套用 patch、建置出可攜 ZIP，不需要在你的電腦安裝任何開發工具。

## 使用方式（建置完成後）

1. 到本 repo 的 Actions 頁面，下載最新一次成功建置的 artifact `pocket-studio-tw-windows-portable`。
2. 解壓縮 ZIP，雙擊 `pocket-monitor.exe`。
3. 第一次使用先選連線方式——家用 Wi-Fi 或電腦熱點（相機連進來），在相機螢幕按配對確認；之後按「連線」一鍵自動找到相機。
4. 程式未經數位簽章，Windows SmartScreen 可能跳警告，點「其他資訊 → 仍要執行」。
5. 任何 Windows 10／11 x64 電腦都能開啟，不需要系統管理員或開發工具。需要 Microsoft Edge WebView2 Runtime（Windows 11 內建；Windows 10 若缺少，程式會顯示繁體中文說明並開啟官方下載頁）。虛擬相機功能需要 Windows 11 22H2 以上，舊系統上只停用該功能，監看與相機控制不受影響。

## 上游與授權

- 監看／控制核心：[Pocket Monitor](https://github.com/fav-devs/Pocket-Monitor)（Apache License 2.0），建置時 clone 固定 commit 並保留其 LICENSE／NOTICE／THIRD-PARTY-NOTICES。我們對上游的修改（見 `scripts/patch-upstream.ps1` 與 `overlay/pocket-studio/ui/replacements.json`，在此標示）：建置腳本的 MSVC 路徑搜尋放寬；前端首頁加入一鍵連線卡（`OneClickHero.tsx`，自製），只連已儲存的 station／熱點相機；首次設定只提供家用 Wi-Fi 與電腦熱點兩種 station 連法；桌面後端連上相機 SoftAP 的兩個入口改為直接拒絕，電腦不會加入相機自己的 Wi-Fi；連線採 single-flight：手動連線會先停止背景的已儲存相機搜尋，同一時間只有一個搜尋／藍牙配對在進行，重複按連線會直接提示正在連線中；首頁／連線／側邊欄／相簿介面文字改為繁體中文；品牌名稱改為 Pocket Studio TW；相簿頁加上「相簿下載即將推出」提示。監看畫面版面沿用上游既有的 Mimo 式設計；Windows 畫面面回到上游設計的子視窗（child HWND，位於 WebView2 下方由 DWM 合成；先前把 Vulkan swapchain 直接 present 到透明主視窗本身，在 AMD Radeon 780M 的 Windows 11 電腦上整窗變白，停用 Mica 仍未解決——Run #37 改回子視窗，`PM_PICTURE_HOST=toplevel` 可切回舊方式測試），Windows 上預設停用 Mica 視窗材質、畫面 inset 強制 0、子視窗黑底並在 resize 時重申 z-order，swapchain 在 Windows 固定 FIFO present、composite alpha 依序選 OPAQUE／PRE_MULTIPLIED，log 記錄 swapchain format／present mode／alpha、視窗尺寸、hole 位置與 watchdog 警告，方便分辨白畫面來源。設定頁（支援）新增「還原預設設定」：清除介面／版面／偏好並重新載入，相機配對與已儲存的家用 Wi-Fi 保留。Run #38 白畫面後續（log 4510da4c：子視窗／FIFO／OPAQUE／Mica 關閉都已生效、介面有連上，但畫面 hole 從未回報、watchdog 觸發）：hole 元件不再只抓一次 DOM node 就靜默放棄——poll／ResizeObserver 無條件安裝、每 tick 重新查詢 node、缺 node 會重試並寫 log，invoke 被拒也會透過新增的 `diagnostics_log` 指令寫進 `pocket-monitor.log`；後端記錄 `picture_set_effects` 作為 hole 元件已掛載的證據；Windows 子視窗改為隱藏 1×1 建立、收到第一個 layout 才顯示全尺寸、layout 消失或 watchdog 觸發就隱藏，`SetWindowPos` 結果一律檢查並記錄失敗；WebView2 預設背景改透明（`WEBVIEW2_DEFAULT_BACKGROUND_COLOR=00000000`，Builder 前設定並記錄；`tauri.conf.json` 的 `backgroundColor: #00000000`），並加上 `--disable-gpu-compositing`。同時修好指令 ACL：`prefs_reset_defaults`（以及同類漏掉的 `station_wifi_scan` 與新增的 `diagnostics_log`）補上 build.rs／capabilities／permissions，之前它們的 invoke 會被 Tauri 拒絕。藍牙身分查詢（另一台電腦 log 196becf6：session 回覆正常、telemetry 持續進來，但身分查詢 07/07 三次完整重連都沒有回覆，同一台相機在另一台電腦卻正常）：身分請求改為每 4 秒重送、接受回覆旗標不同的身分回覆、telemetry 佇列設上限；若仍無回覆，不再直接失敗，而是跳過身分繼續詢問模式／加入 Wi-Fi（身分只是區網搜尋的比對鍵，搜尋本來就接受唯一一台能開啟 session 的相機，之後會在區網上再問它身分並記住）。Wi-Fi 選擇改為電腦目前連線的網路優先：已儲存的 station／家用 Wi-Fi 若與電腦目前 Wi-Fi 不同、或掃描不到，會標示「目前不在範圍」且不自動選取，改用電腦目前的 Wi-Fi；該網路若沒有已儲存密碼，設定流程會要求輸入它的密碼，不會默默套用舊網路的密碼（決策只以布林值寫入 log，不記錄 SSID／密碼）。Wi-Fi 清單的已儲存網路可按「忘記這個網路」，經繁體中文確認後移除 Windows 已儲存設定檔與本程式對該 SSID 的家用／station 記錄（電腦目前連線的網路與相機自己的 Wi-Fi 不可在此忘記）。相機電源關閉再開啟後的自動重新連線：舊 UDP/DUML session 完整拆除，每次重開都是新鮮 session（短 TCP poke、4 秒 handshake、嘗試次數持續累計並退避，不再無限停在第 1 次）；數秒內未恢復就由後端 supervisor 接手，上次 IP/ARP/子網快速探測與藍牙喚醒＋重新加入 Wi-Fi 並行進行，先找到相機者勝出，畫面停留在監看頁顯示繁體中文重新連線狀態，不在首頁與監看頁之間跳動。電腦目前連線的 Wi-Fi 優先於不在範圍的已儲存網路（例如家用網路已儲存、人卻在公司）：不會等它、也不會把相機送去那個網路；目前網路沒有已儲存密碼時立即以繁體中文說明並請使用者到設定輸入。手動連線/中斷連線隨時搶佔自動重新連線（single-flight gate＋generation），電腦永遠不加入相機自己的 Wi-Fi；相機的藍牙位址會記在 station 記錄裡供喚醒使用
- 媒體下載協定參考：[Osmosis](https://github.com/KonradIT/osmosis)（MIT License），只借協定理解，不複製其程式碼。
- FFmpeg：BtbN 的 LGPL shared build（不含 GPL／nonfree 元件），授權檔隨 ZIP 附上。
- 本專案與 SZ DJI Technology Co., Ltd. 無關，未獲其背書。「DJI」「Osmo」「Mimo」為其商標，僅作識別用途。介面圖示與配色為自製，不使用 DJI 素材。

## Repo 結構

- `.github/workflows/build.yml` — Windows 可攜 ZIP 建置流程
- `scripts/patch-upstream.ps1` — 對上游的 patch：MSVC 路徑搜尋＋階段 2 UI 增量（錨點逐字比對、冪等、換行不敏感）
- `scripts/simulate_patch.py` — 本機模擬套用 UI patch 並驗證錨點／冪等／CRLF
- `overlay/pocket-studio/` — 新增模組：`diag_core.py`（階段 1 診斷核心）、`ui/OneClickHero.tsx` 與 `ui/replacements.json`（一鍵連線＋繁中 UI），隨 artifact 一起交付

相簿縮圖診斷：進入相簿會先等相機確認播放模式，播放／下載工作會排隊到播放模式開啟後才送出，不再搶在相機媒體服務開啟前連線。記錄會寫入 `media diag`（playback_entered、in_playback、檔案數、TCP 80/7001）與 `thumb diag`（HTTP 狀態或未回應）。若已列出檔案但 TCP 80 未開啟，畫面會以繁體中文說明，可能是相機在共用 Wi-Fi 模式不開放媒體服務；此時請用 DJI Mimo 或讀卡機匯出，電腦不會改連相機 SoftAP。

本批更新：黑畫面標記按鈕移到錄影鍵左邊（直向／橫向都有間隔）；黑片錄滿 1.5 秒，曝光還原會對照相機回報的模式／ISO／快門重送到數值回來為止；相簿回即時畫面時若退出播放已確認但 in_playback 卡住，會再送拍攝模式切換（回到進相簿前的模式）與 live-view enable，畫面回來後不再無限重試退出；station 連線以記住的 IP 直連探測與區網搜尋、藍牙喚醒平行進行，先找到者勝出、不等藍牙交換；充電中電池圖示與百分比顯示綠色加閃電（像相機螢幕），沒有電池遙測時顯示「—」、不假裝充電或 0%。相機電源關閉再開啟的自動重新連線（station 與相機 Wi-Fi 兩種模式）：偵測到畫面中斷／連線遺失即啟動，拆除舊 session 後持續重試到相機回來為止，不需手動操作（手動連線／中斷隨時可搶佔）；相機 Wi-Fi 模式會自動重回已儲存的相機 Wi-Fi、必要時用藍牙喚醒相機 AP。
