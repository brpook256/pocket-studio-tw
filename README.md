# Pocket Studio TW

Windows 電腦直接無線連 DJI Osmo Pocket 3，不靠手機：即時監看、相機控制、相簿瀏覽與下載。繁體中文介面，一鍵連線。

目前狀態：開發中。這個 repo 只放建置 workflow 與我們的新增模組骨架；GitHub Actions 在 Windows runner 上 clone 上游專案、套用 patch、建置出可攜 ZIP，不需要在你的電腦安裝任何開發工具。

## 使用方式（建置完成後）

1. 到本 repo 的 Actions 頁面，下載最新一次成功建置的 artifact `pocket-studio-tw-windows-portable`。
2. 解壓縮 ZIP，雙擊 `pocket-monitor.exe`。
3. 第一次使用在相機螢幕按配對確認，之後按「連線」一鍵連上。
4. 程式未經數位簽章，Windows SmartScreen 可能跳警告，點「其他資訊 → 仍要執行」。
5. 需要 Microsoft Edge WebView2 Runtime（Windows 11 內建）。

## 上游與授權

- 監看／控制核心：[Pocket Monitor](https://github.com/fav-devs/Pocket-Monitor)（Apache License 2.0），建置時 clone 固定 commit 並保留其 LICENSE／NOTICE／THIRD-PARTY-NOTICES。我們對上游的修改僅限建置腳本的路徑搜尋（見 `scripts/patch-upstream.ps1`），並在此標示。
- 媒體下載協定參考：[Osmosis](https://github.com/KonradIT/osmosis)（MIT License），只借協定理解，不複製其程式碼。
- FFmpeg：BtbN 的 LGPL shared build（不含 GPL／nonfree 元件），授權檔隨 ZIP 附上。
- 本專案與 SZ DJI Technology Co., Ltd. 無關，未獲其背書。「DJI」「Osmo」「Mimo」為其商標，僅作識別用途。介面圖示與配色為自製，不使用 DJI 素材。

## Repo 結構

- `.github/workflows/build.yml` — Windows 可攜 ZIP 建置流程
- `scripts/patch-upstream.ps1` — 對上游建置腳本的最小 patch
- `overlay/pocket-studio/` — 我們的新增模組骨架（階段 1 診斷、一鍵連線、Mimo 式 UI 規劃、相簿下載），隨 artifact 一起交付
