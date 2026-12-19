# Spotify AI

A local web app for macOS that lets you **type or speak** natural commands (like *"play Kesariya"* or *"put on that song from Animal"*) and uses Google's **free Gemini API** to understand your request and control Spotify.

Simple commands like `pause`, `skip`, `volume 40`, and `what's playing` are handled locally with **zero Gemini API calls** to save your free-tier quota.

---

## Features

- **Natural language + voice control** — Type commands or click the mic button (Web Speech API, `en-IN`) to speak.
- **Free Gemini tier friendly** — Local keyword matcher handles basic playback commands without calling Gemini, plus a friendly message on `429` quota errors.
- **Smart device handling** — Finds an active Spotify device or transfers playback to your first available device automatically.
- **Zero-framework dark UI** — One single `index.html` with Spotify-green (`#1db954`) accents.
- **Private & safe** — Your API keys stay in `.env` on the backend and are never sent to the browser.

---

## Setup Flowchart

```mermaid
flowchart TD
    A["Clone this repo"] --> B["Create .venv & install requirements.txt"]
    B --> C["Get FREE Gemini API key\n(Google AI Studio)"]
    B --> D["Create Spotify App\n(Redirect: http://127.0.0.1:8888/callback)"]
    C --> E["Copy .env.example to .env\nand paste all keys"]
    D --> E
    E --> F["Open Spotify Desktop app\n& play any song once"]
    F --> G["Run: python3 app.py"]
    G --> H["Open http://127.0.0.1:8000"]
    H --> I["Send first command\n& approve Spotify login once"]
    I --> J["Ready! Type or speak commands"]
```

## How It Works

```mermaid
flowchart LR
    U["User types or speaks\n(Web Speech API, en-IN)"] --> S["Flask Backend\n127.0.0.1:8000"]
    S --> L{"Simple command?\n(pause, skip, vol, etc.)"}
    L -- "Yes (0 quota)" --> P["Spotipy -> Spotify Web API"]
    L -- "No" --> G["Gemini API (JSON mode)\n{action, query, volume, reply}"]
    G --> P
    P --> R["Chat reply + Track card"]
```

---

## Prerequisites

- **Python 3.10+**
- **Spotify desktop app** installed on your Mac (or another active Spotify device)
- **Spotify Premium** *(required by Spotify's Web API for playback control — see [Free Account Note](#free-spotify-account-note) below)*
- A **Google account** (for the free Gemini API key — no billing required)

---

## Step-by-Step Setup

### 1. Clone the repository & install dependencies

```bash
git clone <your-repo-url>
cd "spotify project"

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Get a FREE Gemini API Key (No Billing)

1. Go to [Google AI Studio API Keys](https://aistudio.google.com/apikey) and sign in with your Google account.
2. Click **Create API key** (no credit card or billing required for the free tier).
3. Copy your API key — you will paste it into `.env` in Step 4.

> **Free-tier tip:** The default model is `gemini-2.5-flash`. If you ever hit free-tier rate limits (`429`), switch to the lighter `flash-lite` model by setting `GEMINI_MODEL=gemini-2.5-flash-lite` in `.env`.

### 3. Create a Spotify App

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and log in.
2. Click **Create app**.
3. Fill in:
   - **App name:** `Spotify AI`
   - **App description:** `Local AI controller for Spotify`
   - **Redirect URIs:** `http://127.0.0.1:8888/callback`
     > **Important:** Use `127.0.0.1`, **not** `localhost`. Spotify rejects `localhost` for new apps.
   - Check **Web API** under *Which API/SDKs are you planning to use?*
4. Click **Save**.
5. Open your app's **Settings** page and copy your **Client ID** and **Client Secret** (click *View client secret*).

> [!IMPORTANT]
> **Spotify Premium Required:** Controlling playback (`play`, `pause`, `resume`, `next`, `previous`, `volume`, `queue`) through the Spotify Web API requires an active **Spotify Premium** subscription. Free Spotify accounts will receive a `PREMIUM_REQUIRED` error.

### 4. Configure your `.env` file

Copy the template:

```bash
cp .env.example .env
```

Open `.env` and fill in your own keys:

```env
# Spotify Developer Dashboard credentials
SPOTIPY_CLIENT_ID=your_spotify_client_id_here
SPOTIPY_CLIENT_SECRET=your_spotify_client_secret_here
SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback

# Free Gemini API key from https://aistudio.google.com/apikey
GEMINI_API_KEY=your_gemini_api_key_here

# Optional: switch to gemini-2.5-flash-lite if free limits run out
GEMINI_MODEL=gemini-2.5-flash
```

> **Security Warning:** Never commit `.env` or `.cache` to GitHub! They are already listed in `.gitignore`. Always push only `.env.example` with placeholder values.

### 5. Run the App

1. Open the **Spotify desktop app** on your Mac and **play any song for 1 second** (this registers your Mac as an available playback device).
2. Start the server:

```bash
source .venv/bin/activate
python3 app.py
```

3. Open your browser to **http://127.0.0.1:8000** *(port `8000` is used instead of `5000` because macOS reserves `5000` for AirPlay Receiver).*
4. Both status dots (`Gemini` and `Spotify`) in the top-right should turn **green**.
5. On your **first Spotify command** (e.g., `what's playing` or `play Kesariya`), a browser prompt will open asking you to log in and authorize Spotify. Approve it — Spotify redirects to `http://127.0.0.1:8888/callback` and caches your session locally in `.cache`.

---

## Optional: Use It Like a Mac App

You can turn the web UI into a standalone window in your Dock:

- **Safari:** Open `http://127.0.0.1:8000` → **File → Add to Dock…** → name it `Spotify AI`.
- **Chrome:** Open `http://127.0.0.1:8000` → **⋮ Menu → Cast, save, and share → Install page as app…**

*(Make sure `python3 app.py` is running in the background whenever you open the app window.)*

---

## Example Commands

**Handled locally (0 Gemini quota used):**
- `pause` / `stop`
- `resume` / `continue`
- `next` / `skip`
- `previous` / `back`
- `volume 40` / `volume 80%` / `set volume to 25` / `mute`
- `what's playing` / `now playing`

**Understood by Gemini:**
- `play Kesariya`
- `play something romantic by Arijit`
- `put on that song from Animal`
- `queue Tum Hi Ho`
- `add Blinding Lights to the queue`

---

## Free Spotify Account Note

Spotify's **Web API** strictly requires **Spotify Premium** for playback commands (`play`, `pause`, `skip`, `volume`, `queue`). Free accounts receive a `PREMIUM_REQUIRED` (403) error.

If you do **not** have Spotify Premium:
- **macOS workaround:** The desktop app can be controlled locally via AppleScript (`osascript`) for play/pause, next/previous, volume, now playing, and opening `spotify:track:` links (queue is not exposed; Free-tier ads/shuffle still apply).
- **Windows workaround:** Media key events (`VK_MEDIA_*`) handle play/pause/skip/volume, and `spotify:track:<id>` URIs open songs in Spotify Desktop.

---

## Troubleshooting

- **"Open Spotify on this laptop and play anything once, then try again"** — Spotify only exposes active/recent devices. Open Spotify, press play once, then retry.
- **"Free Gemini limit reached, try again in a minute"** — Wait a minute or switch `GEMINI_MODEL=gemini-2.5-flash-lite` in `.env`. Simple commands (`pause`, `skip`, `volume 50`, `what's playing`) keep working locally.
- **Premium required error** — Playback control via the Spotify Web API requires Spotify Premium.
- **Redirect URI mismatch on login** — Make sure the Redirect URI in your Spotify Developer Dashboard is **exactly** `http://127.0.0.1:8888/callback` (no `localhost`, no trailing slash).
- **Microphone button not showing** — The mic uses the browser Web Speech API (`en-IN`). It is automatically hidden in unsupported browsers; try Chrome or Safari.

---

## Project Structure

```text
.
├── app.py              # Flask backend, Gemini parser, local matcher & Spotipy controller
├── index.html          # Single-file dark chat frontend (HTML/CSS/JS)
├── requirements.txt    # Python dependencies
├── .env.example        # Safe template for API keys
├── .gitignore          # Keeps .env, .cache, and .venv out of GitHub
└── README.md           # Setup guide & flowcharts
```
