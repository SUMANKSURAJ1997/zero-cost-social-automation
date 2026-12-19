# Zero-Cost Social Media Automation

Replaces your 6 high-frequency Zapier scheduled & webhook workflows with direct **Google Drive**, **YouTube**, **Meta Graph API (Facebook + Instagram)**, and **free-tier Gemini API** calls—so you stay at **\$0/month**.

## Migrated Workflows

| Job Key (`--job`) | Replaces Zapier Workflow | IST Schedule |
|---|---|---|
| `drive_yt_fb` | Daily Google Drive Videos → YouTube (`@surajsumansuraj-f5b`) & FB (`surajsumansuraj`) + delete | 09:30, 13:30, 18:30, 21:30 |
| `drive_ig_reel` | Daily Google Drive Reels → `@suraj_suman_suraj` Instagram + delete | 09:00, 13:00, 18:00, 21:00 |
| `ig_ai` | Daily 3x AI + Logo Posts for Instagram (`@suraj_suman_suraj`) | 09:00, 14:00, 20:00 |
| `fb_7pages_ai` | Daily 3x AI + Logo Posts for All 7 Facebook Pages | 09:00, 14:00, 20:00 |
| `fb_psych_ai` | Daily AI Psychology Posts for Psychology Simplified | 09:00, 13:00, 18:00, 21:00 |
| `webhook_server.py` | REACTION Video → YouTube (`@surajthoughts`) + Facebook (`SurajSuman`) | `POST /webhook/reaction` |

> **Tip:** Once this is running, disable those 6 workflows in Zapier so your Zapier Free plan (100 tasks/month) isn't exhausted.

---

## 1. Install Dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

---

## 2. Configure Free Credentials

### A. Google Drive & YouTube (Free)
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **Google Drive API** and **YouTube Data API v3**.
2. Create an **OAuth 2.0 Client ID** (Desktop App) and download it as `client_secret.json` in this folder.
3. Run the one-time setup to authorize Drive and both YouTube channels:
   ```powershell
   python auth_setup.py
   ```
   This saves refreshable tokens in `tokens/`.

### B. Meta Graph API — Facebook Pages & Instagram (Free)
1. In [Meta for Developers](https://developers.facebook.com/), create an app and generate a **Long-Lived User/Page Access Token** with:
   - `pages_manage_posts`
   - `pages_read_engagement`
   - `instagram_basic`
   - `instagram_content_publish`
2. Put the token in `.env` as `META_ACCESS_TOKEN=...`.

### C. Gemini API Key (Free Tier)
1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Put it in `.env` as `GEMINI_API_KEY=...`. (If omitted, deterministic fallback captions are used.)

---

## 3. Run Locally or on GitHub Actions (\$0)

### Option A: Test Locally
```powershell
# Auto-detect current IST hour/minute
python runner.py --auto

# Or force-run a specific job
python runner.py --job fb_psych_ai --force
```

### Option B: Run Webhook Server Locally
```powershell
python webhook_server.py
```
Send `POST http://localhost:8787/webhook/reaction` with JSON:
```json
{
  "videoUrl": "https://example.com/video.mp4",
  "title": "My Reaction Video",
  "description": "Optional description",
  "tags": ["motivation", "shorts"]
}
```

### Option C: GitHub Actions (Public Repo = Unlimited Free Minutes)
1. Push this folder to a **public** GitHub repository (`.gitignore` excludes `.env`, `client_secret.json`, and `tokens/`).
2. In **Settings → Secrets and variables → Actions**, add:
   - `GOOGLE_DRIVE_TOKEN_JSON` (contents of `tokens/gdrive_token.json`)
   - `YT_SURAJSUMANSURAJ_TOKEN_JSON` (contents of `tokens/yt_surajsumansuraj_token.json`)
   - `YT_SURAJTHOUGHTS_TOKEN_JSON` (contents of `tokens/yt_surajthoughts_token.json`)
   - `META_ACCESS_TOKEN`
   - `GEMINI_API_KEY`
3. `.github/workflows/social-scheduler.yml` will automatically run at `:00` and `:30` every hour.
