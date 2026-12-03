# Trascrittore — local Voxtral meeting transcriber for Mac

**English** · [Italiano](README.it.md)

**100% local** transcription of dictation, video calls and audio files on Apple Silicon Macs, using Mistral's open model **Voxtral Mini 4B Realtime** (Feb 2026) via [MLX](https://github.com/Blaizzy/mlx-audio). No audio ever leaves your Mac.

![Conversation view: each turn in its own bubble, orange for you and blue for the client](docs/screenshots/conversation.png)

- 🪟 **Trascrittore app** with its own Dock icon: find it by typing "Trascrittore" in Spotlight (⌘ Space)
  - **Dictation** and **Record call** buttons with live audio meters (Me / Client)
  - global shortcuts from any app: `⌃⌥D` dictation (pastes at the cursor), `⌃⌥C` call
  - transcription of existing audio or video files
  - closing the window keeps the app in the Dock, so shortcuts keep working
- ⚡ **Live transcription**: while you record, each sentence appears a few seconds after the pause that ends it, so when you stop only the last one is left (can be turned off in the window)
- 🗣 **Who's speaking**: in calls your voice is labelled **Me** and the incoming audio **Client**, with a timestamp for every turn
- 💬 **Conversation view**: each turn in its own bubble, orange for you and blue for the client, editable in place
- 🗂 **Archive** with search, filters, editing and deletion (also at `http://127.0.0.1:8765`, or another free port if that one is taken)
- 🌐 **English and Italian** interface: follows the macOS system language by default, switchable from the app
- 🤖 **Standard MCP server** for Claude Code, LM Studio or any MCP client: list, search, read and fix transcripts, and save notes (e.g. call summaries)

Example of a transcribed call:

```
**Me** [00:00]: Good morning, I sent you the quote yesterday.

**Client** [00:03]: Great, I'll look at it and get back to you by Friday.
```

## Screenshots

| Recording a call (live meters for you and the client) | Dark mode |
|---|---|
| ![Recording a call with live audio meters](docs/screenshots/recording.png) | ![Conversation view in dark mode](docs/screenshots/conversation-dark.png) |

*Screenshots use fictional demo conversations.*

## Lightweight

- The model (~4 GB of RAM, ~2.5 GB on disk) loads **only on first use** and is released after 10 minutes of inactivity.
- Call audio is **not kept** (enable it with `SALVA_AUDIO_CALL` in `motore.py`).
- The MCP server doesn't load the model: it only reads text files.
- Transcripts are plain `.md` files in `~/Documents/Trascrizioni`.

## Privacy

- **Audio and transcripts never leave your Mac.** Transcription runs entirely on the Apple Silicon GPU.
- **The only connection** is the one-time model download from Hugging Face during the first transcription. After that the app works fully offline (`HF_HUB_OFFLINE` is enabled automatically once the model is cached, and telemetry is disabled).
- **The archive server** listens only on `127.0.0.1` and only answers the app window: requests from websites open in your browser (and DNS-rebinding tricks) are rejected.
- **No accounts, no analytics, no cloud.** Transcripts are plain files in `~/Documents/Trascrizioni`.
- **Claude Code / MCP is optional:** when you ask Claude Code to read a transcript, that text is sent to the Claude model like any other message. If you don't want that, simply don't use the MCP server (remove it with `claude mcp remove trascrittore -s user`).

## Tested on

| | |
|---|---|
| Mac | MacBook Pro, Apple **M5**, **24 GB** RAM |
| System | macOS 26.5 |
| Python | 3.12 (via `uv`) |
| Model | `mlx-community/Voxtral-Mini-4B-Realtime-2602-4bit` |
| Memory while transcribing | ~4 GB |
| Speed | a 5-second sentence is transcribed in about 3–5 s |

It should run on any Apple Silicon Mac (M1 or later) with at least 16 GB of RAM, but it has only been tested on the configuration above.

## Installation

Requirements: Apple Silicon Mac, [Homebrew](https://brew.sh), `uv` (`brew install uv`), Xcode or the Command Line Tools (`xcode-select --install`) to compile the small Swift module.

```bash
git clone https://github.com/AlexKingAx/voxtral-meeting-transcriber-mac.git
cd voxtral-meeting-transcriber-mac
./installa.sh
```

The script creates the Python environment, `~/Applications/Trascrittore.app` (with icon, searchable in Spotlight) and registers the `trascrittore` MCP server in Claude Code (if `claude` is installed).

On first launch macOS asks for **Microphone**, **Screen & System Audio Recording** (call audio only, the screen is never recorded), **Accessibility** and **Input Monitoring** (shortcuts and auto-paste). Use headphones for calls, otherwise the microphone also picks up the client from the speakers.

### Video call audio

No setup needed: the app captures everything your Mac plays (Meet, Zoom, Teams, and iPhone calls answered on the Mac via Continuity) with a Core Audio tap, falling back to ScreenCaptureKit. No BlackHole or audio routing required. On the first call macOS asks for the **System Audio Recording** permission for Trascrittore: grant it and reopen the app.

### Microphone

The app uses the microphone currently selected in macOS. You can pick a different one in the window and press **Test** to check how well it hears you. The choice is saved.

## Using it with Claude Code

After installation, you can ask Claude Code things like:

> summarize my last call and save the summary as a note

> search my transcripts for where I talked about the quote with the client

> fix "retineorali" to "reti neurali" in the last call

> from the last call, list the action items and draft a recap email

The server is loaded when a Claude Code session starts: open a new session after installing. To check it's running: `claude mcp list` (you should see `trascrittore: ✔ Connected`).

MCP tools: `elenca_trascrizioni` (list), `cerca_trascrizioni` (search), `leggi_trascrizione` (read), `modifica_trascrizione` (edit), `crea_nota` (create note).

Manual registration:

```bash
claude mcp add trascrittore -s user -- "$PWD/.venv/bin/python" "$PWD/mcp_server.py"
```

## Using it with any MCP client (LM Studio, local models…)

The MCP server is a standard **stdio** server: it works with any app that supports MCP, not just Claude Code. Trascrittore doesn't include or depend on any language model; which model reads your transcripts is entirely up to the client you connect.

For full privacy, connect it to an app running a **local model** (e.g. LM Studio with a small Qwen model): transcripts then never leave your Mac, even when they're being summarized.

Most clients (LM Studio's `mcp.json`, Cursor, Claude Desktop…) use this format; replace the path with where you cloned the repo:

```json
{
  "mcpServers": {
    "trascrittore": {
      "command": "/path/to/voxtral-meeting-transcriber-mac/.venv/bin/python",
      "args": ["/path/to/voxtral-meeting-transcriber-mac/mcp_server.py"]
    }
  }
}
```

Then just ask the model, for example: *"read my last call and list the action items"*.

## Settings

| Setting | Where |
|---|---|
| Interface language | language menu at the bottom left of the window (default: system) |
| Microphone | menu under the audio meters |
| Live transcription | "Live transcription while recording" checkbox (default: on; keeps the model in memory while recording) |
| Keep call audio | `SALVA_AUDIO_CALL` in `motore.py` |
| Minutes before releasing the model | `MINUTI_PRIMA_DI_LIBERARE` in `motore.py` |
| Speaker labels | `me` / `client` in `lingua.py` |

## Files

| File | What it does |
|---|---|
| `app.py` | app window, shortcuts, starts the archive |
| `motore.py` | recording and transcription with Voxtral |
| `archivio.py` | reads/writes `.md` transcripts |
| `lingua.py` | English / Italian texts |
| `web.py` + `archivio.html` | archive interface |
| `audio_sistema.swift` | captures incoming audio (Core Audio tap, ScreenCaptureKit fallback) |
| `icona/` | app icon |
| `mcp_server.py` | MCP server for Claude Code |
| `installa.sh` | full installation |

MIT License.
