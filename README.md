# Trascrittore Voxtral

Trascrizione **100% locale** su Mac Apple Silicon di dettature, videocall e file audio, con il modello open di Mistral **Voxtral Mini 4B Realtime** (feb. 2026) via [MLX](https://github.com/Blaizzy/mlx-audio). Nessun audio lascia il Mac.

- 🎙 **App nella barra dei menu** con scorciatoie globali
  - `⌃⌥D` dettatura: registra, trascrive e incolla il testo dove c'è il cursore
  - `⌃⌥C` call: registra la tua voce + l'audio della chiamata (Meet, Zoom, Teams…), senza BlackHole
  - "Trascrivi file audio…" per registrazioni esistenti
- 🗂 **Archivio in una finestra nativa** (si apre con l'app, niente browser): ricerca, filtri, modifica, eliminazione. Raggiungibile anche su `http://127.0.0.1:8765`
- 🤖 **Server MCP** per Claude Code: elencare, cercare, leggere, correggere le trascrizioni e salvare note (es. riassunti delle call)

## Leggero

- Il modello (~4 GB di RAM, ~2,5 GB su disco) si carica **solo al primo uso** e si libera dopo 10 minuti di inattività.
- L'audio delle call **non viene conservato** (attivabile con `SALVA_AUDIO_CALL` in `motore.py`).
- Il server MCP non carica il modello: legge solo i file di testo.
- Le trascrizioni sono semplici `.md` in `~/Documents/Trascrizioni`.

## Installazione

Requisiti: Mac Apple Silicon, [Homebrew](https://brew.sh), `uv` (`brew install uv`).

```bash
git clone https://github.com/AlexKingAx/trascrittore-voxtral.git
cd trascrittore-voxtral
./installa.sh
```

Lo script crea l'ambiente Python, `~/Applications/Trascrittore.app` e registra il server MCP `trascrizioni` in Claude Code (se `claude` è installato).

Al primo avvio macOS chiederà i permessi **Microfono**, **Accessibilità** e **Monitoraggio input** (per le scorciatoie e l'incolla automatico).

### Audio delle videocall

Nessuna configurazione: l'app cattura da sola l'audio di sistema (Meet, Zoom, Teams…) con ScreenCaptureKit. Alla prima call macOS chiede il permesso **Registrazione schermo e audio di sistema** per Trascrittore: concedilo e riapri l'app. Serve Xcode o i Command Line Tools (`xcode-select --install`) per compilare il piccolo modulo Swift durante l'installazione.

## Uso con Claude Code

Dopo l'installazione, in Claude Code puoi chiedere ad esempio:

> riassumi l'ultima call e salva il riassunto come nota

Strumenti MCP: `elenca_trascrizioni`, `cerca_trascrizioni`, `leggi_trascrizione`, `modifica_trascrizione`, `crea_nota`.

Registrazione manuale:

```bash
claude mcp add trascrizioni -s user -- "$PWD/.venv/bin/python" "$PWD/mcp_server.py"
```

## File

| File | Cosa fa |
|---|---|
| `app.py` | app barra dei menu, scorciatoie, avvio archivio web |
| `motore.py` | registrazione e trascrizione con Voxtral |
| `archivio.py` | lettura/scrittura delle trascrizioni `.md` |
| `web.py` + `archivio.html` | interfaccia archivio |
| `finestra.py` | finestra nativa dell'archivio |
| `mcp_server.py` | server MCP per Claude Code |
| `installa.sh` | installazione completa |

Licenza MIT.
