import json
import os
import re
import socket
import time
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
import spotipy
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyOAuth

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip() or "gemini-2.5-flash"

APP_HOST = (os.getenv("HOST") or "127.0.0.1").strip() or "127.0.0.1"
try:
    APP_PORT = int((os.getenv("PORT") or "8000").strip())
except ValueError:
    APP_PORT = 8000

SPOTIPY_CLIENT_ID = (os.getenv("SPOTIPY_CLIENT_ID") or "").strip()
SPOTIPY_CLIENT_SECRET = (os.getenv("SPOTIPY_CLIENT_SECRET") or "").strip()
SPOTIPY_REDIRECT_URI = (
    os.getenv("SPOTIPY_REDIRECT_URI") or "http://127.0.0.1:8888/callback"
).strip()

SPOTIFY_SCOPES = (
    "user-modify-playback-state "
    "user-read-playback-state "
    "user-read-currently-playing"
)

ALLOWED_ACTIONS = {
    "play",
    "queue",
    "pause",
    "resume",
    "next",
    "previous",
    "volume",
    "now_playing",
    "chat",
}

NO_DEVICE_MESSAGE = (
    "Open Spotify on your computer or phone and play anything once, then try again"
)
QUOTA_EXCEEDED_MESSAGE = (
    "Free Gemini limit reached, try again in a minute"
)
PREMIUM_REQUIRED_MESSAGE = (
    "Spotify Premium is required to control playback through the Spotify Web API."
)

SYSTEM_PROMPT = """You are Spotify AI, a concise music assistant that controls the user's Spotify playback.
Understand the user's request (including Hindi/Bollywood/English song references, artists, movies, moods, and typos) and respond with ONE JSON object with EXACTLY these keys:
{
  "action": "play" | "queue" | "pause" | "resume" | "next" | "previous" | "volume" | "now_playing" | "chat",
  "query": string or null,
  "volume": integer 0-100 or null,
  "reply": short friendly string
}

Rules:
- Use "play" when the user wants to play/listen to a specific song, artist, mood, or movie track right now. Put a clean Spotify search query in "query" (e.g., "Kesariya Arijit Singh").
- Use "queue" when the user wants to add a song to the queue / play next later. Put a clean Spotify search query in "query".
- Use "pause", "resume", "next", "previous", "now_playing" for those playback actions.
- Use "volume" with an integer 0-100 in "volume" when the user asks to set volume.
- Use "chat" for greetings, music questions, or anything that does not map to a playback action.
- Output ONLY valid JSON. Do not wrap in markdown code fences.
"""

app = Flask(__name__, static_folder=None)

_genai_client: Optional[genai.Client] = None
_spotify_client: Optional[spotipy.Spotify] = None


def _is_placeholder(value: str) -> bool:
    if not value:
        return True
    lower = value.lower()
    return lower.startswith("your_") and lower.endswith("_here")


def is_gemini_configured() -> bool:
    return not _is_placeholder(GEMINI_API_KEY)


def is_spotify_configured() -> bool:
    return not _is_placeholder(SPOTIPY_CLIENT_ID) and not _is_placeholder(SPOTIPY_CLIENT_SECRET)


def get_genai_client() -> Optional[genai.Client]:
    global _genai_client
    if not is_gemini_configured():
        return None
    if _genai_client is None:
        _genai_client = genai.Client(api_key=GEMINI_API_KEY)
    return _genai_client


def get_spotify_client() -> spotipy.Spotify:
    global _spotify_client
    if not is_spotify_configured():
        raise ValueError(
            "Spotify credentials are missing. Add SPOTIPY_CLIENT_ID and "
            "SPOTIPY_CLIENT_SECRET to your .env file and restart the app."
        )
    if _spotify_client is None:
        auth_manager = SpotifyOAuth(
            client_id=SPOTIPY_CLIENT_ID,
            client_secret=SPOTIPY_CLIENT_SECRET,
            redirect_uri=SPOTIPY_REDIRECT_URI,
            scope=SPOTIFY_SCOPES,
            cache_path=str(BASE_DIR / ".cache"),
            open_browser=True,
        )
        _spotify_client = spotipy.Spotify(auth_manager=auth_manager)
    return _spotify_client


def match_local_command(text: str) -> Optional[dict[str, Any]]:
    """Handle simple playback commands locally to save free-tier Gemini quota."""
    cleaned = re.sub(r"[.!?,]+$", "", text.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)

    if cleaned in {"pause", "stop", "pause music", "pause song", "stop music", "stop song"}:
        return {"action": "pause", "query": None, "volume": None, "reply": "Paused."}

    if cleaned in {"resume", "continue", "unpause", "play again", "resume music", "continue playing"}:
        return {"action": "resume", "query": None, "volume": None, "reply": "Resuming playback."}

    if cleaned in {"next", "skip", "next song", "skip song", "skip track", "next track"}:
        return {"action": "next", "query": None, "volume": None, "reply": "Skipped to the next track."}

    if cleaned in {"previous", "back", "prev", "previous song", "last song", "go back", "previous track"}:
        return {"action": "previous", "query": None, "volume": None, "reply": "Went back to the previous track."}

    if cleaned in {
        "what's playing",
        "whats playing",
        "what is playing",
        "now playing",
        "current song",
        "current track",
        "what song is this",
        "which song is this",
        "song name",
    }:
        return {"action": "now_playing", "query": None, "volume": None, "reply": ""}

    vol_match = re.fullmatch(
        r"(?:set\s+)?(?:the\s+)?(?:volume|vol)(?:\s+to)?\s+(\d{1,3})\s*%?",
        cleaned,
    )
    if vol_match:
        level = max(0, min(100, int(vol_match.group(1))))
        return {
            "action": "volume",
            "query": None,
            "volume": level,
            "reply": f"Set volume to {level}%.",
        }

    if cleaned in {"mute", "volume mute"}:
        return {"action": "volume", "query": None, "volume": 0, "reply": "Muted playback."}

    return None


def _is_rate_limit_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code == 429:
        return True
    msg = str(exc).lower()
    return (
        "429" in msg
        or "resource_exhausted" in msg
        or "quota" in msg
        or "rate limit" in msg
        or "rate_limit" in msg
        or "too many requests" in msg
    )


def ask_gemini(user_message: str) -> dict[str, Any]:
    client = get_genai_client()
    if client is None:
        return {
            "action": "chat",
            "query": None,
            "volume": None,
            "reply": (
                "GEMINI_API_KEY is missing. Get a free key at "
                "https://aistudio.google.com/apikey, add it to .env, and restart the app. "
                "Simple commands like pause, skip, volume 40, and what's playing still work!"
            ),
        }

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=user_message,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
    except genai_errors.APIError as exc:
        if _is_rate_limit_error(exc):
            raise RuntimeError(QUOTA_EXCEEDED_MESSAGE) from exc
        raise RuntimeError(f"Gemini error: {exc.message or str(exc)}") from exc
    except Exception as exc:
        if _is_rate_limit_error(exc):
            raise RuntimeError(QUOTA_EXCEEDED_MESSAGE) from exc
        raise RuntimeError(f"Could not reach Gemini: {exc}") from exc

    raw_text = (getattr(response, "text", None) or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini returned an empty response. Please try again.")

    # Strip accidental markdown fences if any slip through
    if raw_text.startswith("```"):
        raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
        raw_text = re.sub(r"\s*```$", "", raw_text)

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError("I didn't quite catch that response from Gemini. Please try again.") from exc

    if not isinstance(data, dict):
        raise RuntimeError("Unexpected response format from Gemini. Please try again.")

    action = str(data.get("action") or "chat").strip().lower()
    if action not in ALLOWED_ACTIONS:
        action = "chat"

    query = data.get("query")
    if query is not None:
        query = str(query).strip() or None

    volume = data.get("volume")
    if volume is not None:
        try:
            volume = max(0, min(100, int(volume)))
        except (TypeError, ValueError):
            volume = None

    reply = str(data.get("reply") or "").strip()

    return {"action": action, "query": query, "volume": volume, "reply": reply}


def _format_spotify_error(exc: SpotifyException) -> str:
    msg = (exc.msg or str(exc)).strip()
    lower = msg.lower()
    reason = (getattr(exc, "reason", None) or "").upper()

    if "PREMIUM_REQUIRED" in reason or "premium required" in lower or (
        exc.http_status == 403 and "premium" in lower
    ):
        return PREMIUM_REQUIRED_MESSAGE
    if "NO_ACTIVE_DEVICE" in reason or "no active device" in lower or exc.http_status == 404:
        return NO_DEVICE_MESSAGE
    if exc.http_status == 401:
        return "Spotify login expired. Try again to re-authorize your account."
    if exc.http_status == 429:
        return "Spotify is temporarily rate-limiting requests. Try again in a few seconds."
    return f"Spotify error: {msg}"


def _ensure_active_device(sp: spotipy.Spotify) -> tuple[Optional[str], Optional[str]]:
    """Return (device_id, error_message). Transfers playback if needed."""
    result = sp.devices() or {}
    devices = result.get("devices") or []

    if not devices:
        return None, NO_DEVICE_MESSAGE

    active = next((d for d in devices if d.get("is_active")), None)
    if active and active.get("id"):
        return active["id"], None

    target_id = devices[0].get("id")
    if not target_id:
        return None, NO_DEVICE_MESSAGE

    sp.transfer_playback(device_id=target_id, force_play=False)
    time.sleep(0.35)
    return target_id, None


def _track_info(track: dict[str, Any]) -> dict[str, Any]:
    artists = ", ".join(a.get("name", "") for a in track.get("artists", []) if a.get("name"))
    album = track.get("album") or {}
    images = album.get("images") or []
    return {
        "name": track.get("name") or "Unknown track",
        "artists": artists or "Unknown artist",
        "album": album.get("name") or "",
        "uri": track.get("uri") or "",
        "image": images[0]["url"] if images else None,
        "url": (track.get("external_urls") or {}).get("spotify"),
    }


def _search_top_track(sp: spotipy.Spotify, query: str) -> Optional[dict[str, Any]]:
    results = sp.search(q=query, type="track", limit=1) or {}
    items = (results.get("tracks") or {}).get("items") or []
    return items[0] if items else None


def execute_action(command: dict[str, Any]) -> dict[str, Any]:
    action = command["action"]
    query = command.get("query")
    volume = command.get("volume")
    reply = command.get("reply") or ""

    if action == "chat":
        return {"reply": reply or "Ask me to play a song, skip, pause, or change the volume!", "track": None}

    try:
        sp = get_spotify_client()

        if action == "now_playing":
            current = sp.current_playback()
            if not current or not current.get("item"):
                return {"reply": "Nothing is playing right now.", "track": None}
            info = _track_info(current["item"])
            status = "Playing" if current.get("is_playing") else "Paused"
            return {
                "reply": f"{status}: {info['name']} by {info['artists']}",
                "track": info,
            }

        device_id, err = _ensure_active_device(sp)
        if err:
            return {"reply": err, "track": None}

        if action == "play":
            if not query:
                return {"reply": "Tell me which song or artist you want to play.", "track": None}
            track = _search_top_track(sp, query)
            if not track:
                return {"reply": f"I couldn't find any track matching \"{query}\".", "track": None}
            info = _track_info(track)
            sp.start_playback(device_id=device_id, uris=[info["uri"]])
            return {
                "reply": f"Playing {info['name']} by {info['artists']}",
                "track": info,
            }

        if action == "queue":
            if not query:
                return {"reply": "Tell me which song you want to add to the queue.", "track": None}
            track = _search_top_track(sp, query)
            if not track:
                return {"reply": f"I couldn't find any track matching \"{query}\".", "track": None}
            info = _track_info(track)
            sp.add_to_queue(uri=info["uri"], device_id=device_id)
            return {
                "reply": f"Added to queue: {info['name']} by {info['artists']}",
                "track": info,
            }

        if action == "pause":
            sp.pause_playback(device_id=device_id)
            return {"reply": reply or "Paused.", "track": None}

        if action == "resume":
            sp.start_playback(device_id=device_id)
            return {"reply": reply or "Resuming playback.", "track": None}

        if action == "next":
            sp.next_track(device_id=device_id)
            return {"reply": reply or "Skipped to the next track.", "track": None}

        if action == "previous":
            sp.previous_track(device_id=device_id)
            return {"reply": reply or "Went back to the previous track.", "track": None}

        if action == "volume":
            if volume is None:
                return {"reply": "Give me a volume between 0 and 100 (e.g., \"volume 40\").", "track": None}
            sp.volume(volume, device_id=device_id)
            return {"reply": f"Volume set to {volume}%.", "track": None}

        return {"reply": "I'm not sure how to do that yet.", "track": None}

    except SpotifyException as exc:
        return {"reply": _format_spotify_error(exc), "track": None}
    except ValueError as exc:
        return {"reply": str(exc), "track": None}
    except Exception as exc:
        return {"reply": f"Something went wrong talking to Spotify: {exc}", "track": None}


@app.route("/", methods=["GET"])
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/api/status", methods=["GET"])
def status():
    return jsonify(
        {
            "gemini_configured": is_gemini_configured(),
            "spotify_configured": is_spotify_configured(),
            "model": GEMINI_MODEL,
        }
    )


@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        payload = request.get_json(silent=True) or {}
        message = str(payload.get("message") or "").strip()
        if not message:
            return jsonify({"reply": "Type or say a command first.", "action": "chat", "source": "system", "track": None})

        local_cmd = match_local_command(message)
        if local_cmd is not None:
            result = execute_action(local_cmd)
            return jsonify(
                {
                    "reply": result["reply"],
                    "action": local_cmd["action"],
                    "source": "local",
                    "track": result.get("track"),
                }
            )

        gemini_cmd = ask_gemini(message)
        result = execute_action(gemini_cmd)
        return jsonify(
            {
                "reply": result["reply"],
                "action": gemini_cmd["action"],
                "source": "gemini",
                "track": result.get("track"),
            }
        )
    except RuntimeError as exc:
        return jsonify({"reply": str(exc), "action": "error", "source": "gemini", "track": None})
    except Exception as exc:
        return jsonify(
            {
                "reply": f"Unexpected error: {exc}",
                "action": "error",
                "source": "system",
                "track": None,
            }
        )


def _get_lan_ip() -> Optional[str]:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def print_startup_checks() -> None:
    print("\n=== Spotify AI ===")
    print(f"Local URL    : http://127.0.0.1:{APP_PORT}")
    if APP_HOST == "0.0.0.0":
        lan_ip = _get_lan_ip()
        if lan_ip:
            print(f"Mobile URL   : http://{lan_ip}:{APP_PORT} (same Wi-Fi)")
    print(f"Gemini model : {GEMINI_MODEL}")
    if not is_gemini_configured():
        print(
            "\n[!] GEMINI_API_KEY is missing!\n"
            "    Get a free Gemini API key (no billing) at:\n"
            "    https://aistudio.google.com/apikey\n"
            "    Then add GEMINI_API_KEY=... to your .env file and restart.\n"
        )
    if not is_spotify_configured():
        print(
            "[!] Spotify credentials (SPOTIPY_CLIENT_ID / SPOTIPY_CLIENT_SECRET) are missing.\n"
            "    Copy .env.example to .env and fill them in from https://developer.spotify.com/dashboard\n"
            f"    Use Redirect URI exactly: {SPOTIPY_REDIRECT_URI}\n"
        )


if __name__ == "__main__":
    print_startup_checks()
    app.run(host=APP_HOST, port=APP_PORT, debug=False)
