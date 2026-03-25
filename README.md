# Omi French ↔ English Real-Time Translator

Turn your Omi AI device into a live French–English translation assistant.

**What it does:**
- Receives real-time French speech transcripts from your Omi device
- Translates French → English and pushes the translation to your phone via Omi notifications
- Serves a web UI where you type English replies → translated to French so you can say it out loud

---

## Quick Setup (15 minutes)

### 1. Get your API keys

| Key | Where to get it |
|-----|----------------|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com |
| `OMI_APP_ID` + `OMI_APP_SECRET` | https://h.omi.me/apps (create an app) |

### 2. Deploy to Railway (free tier works fine)

1. Go to https://railway.app and create a new project
2. Choose **"Deploy from GitHub repo"** (push this folder to a GitHub repo first), or use **"Deploy from template"**
3. Add these environment variables in Railway's dashboard:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   OMI_APP_ID=your_omi_app_id
   OMI_APP_SECRET=your_omi_app_secret
   ```
4. Railway will auto-detect the `Procfile` and deploy. Note your public URL (e.g. `https://omi-translator.up.railway.app`)

> **Alternative: Render.com** — also free. Create a Web Service, set build command to `pip install -r requirements.txt`, start command to `uvicorn main:app --host 0.0.0.0 --port $PORT`.

### 3. Create your Omi App

1. Open the Omi mobile app
2. Go to **Explore → Create an App**
3. Select capability: **Real-Time Transcript**
4. Webhook URL: `https://your-railway-url.up.railway.app/webhook/transcript`
5. Install the app on your account
6. Find your UID: In the Omi app → Settings → scroll to find your User ID

### 4. Open the web UI

Visit `https://your-railway-url.up.railway.app` on your phone browser:
- Enter your Omi UID and tap **Listen**
- Start speaking French — translations appear in real-time
- Type your English reply in the box at the bottom → tap **Translate** to get the French version to say out loud

---

## Running locally (for testing)

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
export OMI_APP_ID=your_app_id
export OMI_APP_SECRET=your_app_secret
uvicorn main:app --reload --port 8000
```

Use [ngrok](https://ngrok.com) to expose your local server:
```bash
ngrok http 8000
# Copy the https URL and use it as the Omi webhook URL
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/webhook/transcript?uid=X&session_id=Y` | Omi real-time transcript webhook |
| `POST` | `/translate/to-french` | Translate English → French |
| `GET` | `/translations/{uid}?since=N` | Poll latest translations for the UI |
| `DELETE` | `/translations/{uid}` | Clear translation history |
| `GET` | `/` | Web UI |
| `GET` | `/health` | Health check |

---

## Troubleshooting

- **No translations showing up?** Check Railway logs and verify `ANTHROPIC_API_KEY` is set.
- **Push notifications not working?** Make sure `OMI_APP_ID` and `OMI_APP_SECRET` are set correctly.
- **Omi not sending to webhook?** Make sure your app is installed and your device is connected.
