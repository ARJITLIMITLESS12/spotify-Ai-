# Spotify AI

A local web app for **macOS, Windows, Linux, and Mobile** that lets you **type or speak** natural commands (like *"play Kesariya"* or *"put on that song from Animal"*) and uses Google's **free Gemini API** to understand your request and control Spotify.

Simple commands like `pause`, `skip`, `volume 40`, and `what's playing` are handled locally with **zero Gemini API calls** to save your free-tier quota.

---

## Features

- **Cross-platform & mobile-ready** — Works on macOS, Windows, Linux, iOS, and Android with a responsive, safe-area-aware UI.
- **Natural language + voice control** — Type commands or click the mic button (Web Speech API, `en-IN`) to speak.
- **Free Gemini tier friendly** — Local keyword matcher handles basic playback commands without calling Gemini, plus a friendly message on `429` quota errors.
- **Smart device handling** — Finds an active Spotify device (computer or phone) or transfers playback to your first available device automatically.
- **Zero-framework dark UI** — One single `index.html` with Spotify-green (`#1db954`) accents.
- **Private & safe** — Your API keys stay in `.env` on the backend and are never sent to the browser.

---

## Setup Flowchart

```mermaid
flowchart TD
    A["Clone this repo"] --> B["Create .venv & install requirements.txt\n(macOS / Linux / Windows)"]
    B --> C["Get FREE Gemini API key\n(Google AI Studio)"]
    B --> D["Create Spotify App\n(Redirect: http://127.0.0.1:8888/callback)"]
    C --> E["Copy .env.example to .env\nand paste all keys"]
    D --> E
    E --> F["Open Spotify on computer or phone\n& play any song once"]
    F --> G["Run: python app.py"]
    G --> H["Open http://127.0.0.1:8000\n(or LAN IP on mobile)"]
    H --> I["Send first command\n& approve Spotify login once"]
    I --> J["Ready! Type or speak commands"]
```

## How It Works

```mermaid
flowchart LR
    U["User types or speaks\n(Desktop or Mobile browser)"] --> S["Flask Backend\nPort 8000"]
    S --> L{"Simple command?\n(pause, skip, vol, etc.)"}
    L -- "Yes (0 quota)" --> P["Spotipy -> Spotify Web API"]
    L -- "No" --> G["Gemini API (JSON mode)\n{action, query, volume, reply}"]
    G --> P
    P --> R["Chat reply + Track card"]
```

## Platform Flowchart (macOS, Windows & Mobile)

```mermaid
flowchart TD
    Start["Which device are you using?"] --> Mac["macOS"]
    Start --> Win["Windows"]
    Start --> Mob["Mobile (iOS / Android)"]

    Mac --> Mac1["python3 -m venv .venv\nsource .venv/bin/activate\npip install -r requirements.txt"]
    Mac1 --> Mac2["python3 app.py"]
    Mac2 --> Mac3["Open http://127.0.0.1:8000\nSafari: File -> Add to Dock"]

    Win --> Win1["py -m venv .venv\n.venv\\Scripts\\Activate.ps1\npip install -r requirements.txt"]
    Win1 --> Win2["python app.py"]
    Win2 --> Win3["Open http://127.0.0.1:8000\nEdge/Chrome: Install site as app"]

    Mob --> Mob1["Run server on Mac or Windows PC\nwith HOST=0.0.0.0 in .env"]
    Mob1 --> Mob2["Do first Spotify login once\non the computer browser"]
    Mob2 --> Mob3["Phone on same Wi-Fi:\nopen http://<computer-ip>:8000"]
    Mob3 --> Mob4["Safari/Chrome: Add to Home Screen"]
```

| Platform | Start Command | Open URL | Install as App |
| --- | --- | --- | --- |
| **macOS** | `python3 app.py` | `http://127.0.0.1:8000` | Safari → **File → Add to Dock…** |
| **Windows** | `python app.py` | `http://127.0.0.1:8000` | Edge/Chrome → **Install this site as an app** |
| **Linux** | `python3 app.py` | `http://127.0.0.1:8000` | Chrome → **Install page as app…** |
| **Mobile (iOS / Android)** | Run on PC with `HOST=0.0.0.0` | `http://<PC-LAN-IP>:8000` | **Add to Home Screen** |

---

## Prerequisites

- **Python 3.10+**
- **Spotify app** on your Mac, Windows PC, or phone (any active device)
- **Spotify Premium** *(required by Spotify's Web API for playback control — see below)*
- A **Google account** (for the free Gemini API key — no billing required)

---

## Step-by-Step Setup

### 1. Clone the repository & install dependencies

**macOS / Linux:**
```bash
git clone <your-repo-url>
cd "spotify project"

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
git clone <your-repo-url>
cd "spotify project"

py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Windows CMD users can activate with `.venv\Scripts\activate.bat` instead.)*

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

- **macOS / Linux:** `cp .env.example .env`
- **Windows (PowerShell):** `copy .env.example .env`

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

# Optional: set HOST=0.0.0.0 to open Spotify AI from your phone on the same Wi-Fi
HOST=127.0.0.1
PORT=8000
```

> **Security Warning:** Never commit `.env` or `.cache` to GitHub! They are already listed in `.gitignore`. Always push only `.env.example` with placeholder values.

### 5. Run the App

1. Open **Spotify** on your computer or phone and **play any song for 1 second** (this registers your device as available).
2. Start the server:
   - **macOS / Linux:** `python3 app.py`
   - **Windows:** `python app.py`
3. Open **http://127.0.0.1:8000** in your browser *(port `8000` is used instead of `5000` to avoid conflicts with macOS AirPlay Receiver).*
4. Both status dots (`Gemini` and `Spotify`) in the top-right should turn **green**.
5. On your **first Spotify command** (e.g., `what's playing` or `play Kesariya`), a browser prompt will open on your computer asking you to log in and authorize Spotify. Approve it — Spotify redirects to `http://127.0.0.1:8888/callback` and caches your session locally in `.cache`.

---

## Use It Like an App (macOS, Windows & Mobile)

### On macOS
- **Safari:** Open `http://127.0.0.1:8000` → **File → Add to Dock…** → name it `Spotify AI`.
- **Chrome:** Open `http://127.0.0.1:8000` → **⋮ Menu → Cast, save, and share → Install page as app…**

### On Windows
- **Edge:** Open `http://127.0.0.1:8000` → **⋯ Menu → Apps → Install this site as an app**.
- **Chrome:** Open `http://127.0.0.1:8000` → **⋮ Menu → Cast, save, and share → Install page as app…**

### On Mobile (iOS / Android)
1. In `.env` on your computer, change:
   ```env
   HOST=0.0.0.0
   ```
2. Restart `app.py` — the terminal will print a **Mobile URL** like `http://192.168.1.42:8000`.
3. Connect your phone to the **same Wi-Fi** and open that URL in Safari (iOS) or Chrome (Android).
   - *(On Windows, allow Python through Windows Defender Firewall for Private Networks if prompted.)*
4. **Add to Home Screen** for a full-screen app feel:
   - **iOS Safari:** Share icon → **Add to Home Screen**.
   - **Android Chrome:** **⋮ Menu → Add to Home screen**.

> **Mobile note:** Do your first-time Spotify login on your computer browser (since Spotify redirects to `http://127.0.0.1:8888/callback`). After that, your phone controls Spotify seamlessly through the cached session! Also, most mobile browsers require **HTTPS** for microphone access on non-localhost URLs, so voice input may be disabled over plain `http://192.168...` while typing works everywhere.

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
- **macOS workaround:** Control Spotify Desktop locally via AppleScript (`osascript`) for play/pause, next/previous, volume, now playing, and opening `spotify:track:` links (queue is not exposed; Free-tier ads/shuffle still apply).
- **Windows workaround:** Send media key events (`VK_MEDIA_*`) for play/pause/skip/volume, and open `spotify:track:<id>` URIs in Spotify Desktop.

---

## Troubleshooting

- **"Open Spotify on your computer or phone and play anything once, then try again"** — Spotify only exposes active/recent devices. Open Spotify, press play once, then retry.
- **"Free Gemini limit reached, try again in a minute"** — Wait a minute or switch `GEMINI_MODEL=gemini-2.5-flash-lite` in `.env`. Simple commands (`pause`, `skip`, `volume 50`, `what's playing`) keep working locally.
- **Premium required error** — Playback control via the Spotify Web API requires Spotify Premium.
- **Redirect URI mismatch on login** — Make sure the Redirect URI in your Spotify Developer Dashboard is **exactly** `http://127.0.0.1:8888/callback` (no `localhost`, no trailing slash).
- **Phone can't connect** — Make sure `HOST=0.0.0.0` is set in `.env`, both devices are on the same Wi-Fi, and your firewall allows port `8000` on private networks.
- **Microphone button not showing** — The mic uses the browser Web Speech API (`en-IN`). It is automatically hidden in unsupported browsers or non-HTTPS mobile origins.

---

## Project Structure

```text
.
├── app.py              # Cross-platform Flask backend, Gemini parser, local matcher & Spotipy controller
├── index.html          # Responsive single-file dark chat UI (desktop & mobile)
├── requirements.txt    # Python dependencies
├── .env.example        # Safe template for API keys & optional HOST/PORT
├── .gitignore          # Keeps .env, .cache, and .venv out of GitHub
└── README.md           # Setup guide, flowcharts & platform instructions
```
