# Hermes 監控儀表板

[English](README.md)｜繁體中文

這是一個輕量、可自行部署的儀表板，用來監控 **macOS 主機** 與本機 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 執行狀態。

> **隱私與安全提醒**：本儀表板可能顯示主機效能、區網 IP、Hermes 工作階段中繼資料、模型用量與 Gateway 狀態。請將它視為私有管理工具；未設定 HTTPS 與驗證機制前，請勿直接公開到網際網路。

## 可監控項目

- **macOS 主機狀態**：CPU、記憶體、磁碟使用量、溫度／熱狀態、資源使用量較高的程序與本機 IP。
- **Hermes 狀態**：安裝版本、預設 Provider／Model、Gateway 狀態、已連線平台與 Hermes 相關程序。
- **用量資訊**：最近 24 小時／7 天／30 天 Token 總計、各模型用量、近期工作階段，以及 24 小時／30 天歷史圖表。
- **安全性**：透過環境變數啟用 HTTP Basic Authentication。

## 前置需求

- macOS（主機效能資訊的取得方式為 macOS 專用）
- Python 3.9 或以上（僅使用 Python 標準函式庫，無須執行 `pip install`）
- 若要顯示 Hermes 相關狀態與用量資料，需先在本機安裝 Hermes Agent
- 若要從外部連線，建議搭配可提供 HTTPS 的反向代理、Tunnel 或 Tailscale

## 快速開始

```bash
git clone https://github.com/ericpan001/hermes-monitor-dashboard.git
cd hermes-monitor-dashboard
cp .env.example .env.dashboard
```

編輯 `.env.dashboard`，並設定**足夠長且不重複使用**的密碼：

```dotenv
DASHBOARD_BASIC_AUTH_USER=dashboard
DASHBOARD_BASIC_AUTH_PASS=請改成一組長且隨機的密碼
DASHBOARD_PUBLIC_BASE_URL=https://dash.example.com
DASHBOARD_LAUNCHD_LABEL=com.example.hermes-monitor-dashboard
```

啟動儀表板：

```bash
bash ./start-dashboard.sh
```

接著開啟 <http://127.0.0.1:8765>。

### 本機健康檢查

```bash
curl -i http://127.0.0.1:8765/health
```

正常時會回傳 `HTTP/1.0 200 OK`，內容為 `ok`。

> `/health` 刻意不設驗證，方便反向代理或 Tunnel 進行健康檢查。若已同時設定 Basic Auth 的帳號與密碼，儀表板介面與 `/api/status` 會受到 Basic Auth 保護。

## 設定 Hermes 資料位置

預設會從 `~/.hermes/` 讀取 Hermes 資料。若使用其他 Hermes Profile 或其他資料夾，可在啟動前設定 `HERMES_HOME`，或將它加入 `.env.dashboard`：

```dotenv
HERMES_HOME=/path/to/hermes-home
```

儀表板只會**讀取**以下資料，不會修改 Hermes 設定或工作階段資料：

- `state.db`：工作階段與 Token 歷史資料
- `config.yaml`：預設 Provider／Model
- `gateway_state.json`：Gateway 與平台連線狀態

## 設為 macOS 開機／登入後自動啟動（LaunchAgent）

1. 複製範本：

   ```bash
   cp examples/com.example.hermes-monitor-dashboard.plist \
     "$HOME/Library/LaunchAgents/com.example.hermes-monitor-dashboard.plist"
   ```

2. 編輯剛複製的 plist，將兩處 `__PROJECT_DIR__` 替換成此專案的**絕對路徑**，例如：

   ```text
   /Users/your-name/hermes-monitor-dashboard
   ```

3. 載入 LaunchAgent（若修改過 Label，請一併替換）：

   ```bash
   launchctl bootstrap "gui/$(id -u)" \
     "$HOME/Library/LaunchAgents/com.example.hermes-monitor-dashboard.plist"
   ```

4. 確認服務狀態：

   ```bash
   launchctl print "gui/$(id -u)/com.example.hermes-monitor-dashboard"
   ```

下列工具腳本會使用 `.env.dashboard` 內的 `DASHBOARD_LAUNCHD_LABEL`：

```bash
./status-dashboard.sh
./restart-dashboard.sh
./log-dashboard.sh
```

## 從外部連線時的安全檢查清單

若透過 Cloudflare Tunnel、Tailscale 或反向代理對外提供服務：

- 務必保留 `DASHBOARD_BASIC_AUTH_USER` 與 `DASHBOARD_BASIC_AUTH_PASS`。
- 在 Tunnel 或反向代理層終止 TLS，確保使用 HTTPS。
- **絕對不要**提交 `.env.dashboard`、Tunnel 憑證、logs 或已填入真實路徑的 plist。
- 有條件時，使用 Access Policy／身分驗證限制外部存取。
- 請將 `/api/status` 視為敏感端點：它包含系統與工作階段的營運中繼資料。

## 專案結構

```text
app.py                         Python HTTP Server 與狀態 API
static/index.html              儀表板頁面
static/app.js                  前端渲染與歷史圖表
static/styles.css              儀表板樣式
.env.example                   安全的設定檔範本
start-dashboard.sh             啟動腳本
status-dashboard.sh            服務狀態與健康檢查腳本
restart-dashboard.sh           LaunchAgent 重啟腳本
log-dashboard.sh               本機 log 檢視腳本
examples/*.plist               可攜式 LaunchAgent 範本
```

## 開發前檢查

```bash
python3 -m py_compile app.py
bash -n start-dashboard.sh status-dashboard.sh restart-dashboard.sh log-dashboard.sh
```

## 授權與聲明

本專案以現況提供。Hermes Agent 由 [Nous Research](https://github.com/NousResearch/hermes-agent) 維護。
