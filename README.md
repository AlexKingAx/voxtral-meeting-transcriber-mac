# Trascrittore Voxtral

Trascrizione **100% locale** su Mac Apple Silicon di dettature, videocall e file audio, con il modello open di Mistral **Voxtral Mini 4B Realtime** (feb. 2026) via [MLX](https://github.com/Blaizzy/mlx-audio). Nessun audio lascia il Mac.

- 🪟 **App Trascrittore** con icona nel Dock: la trovi cercando "Trascrittore" con Spotlight (⌘ Spazio)
  - pulsanti **Dettatura** e **Registra call** con grafici audio in tempo reale (Io / Cliente)
  - scorciatoie globali da qualsiasi app: `⌃⌥D` dettatura (incolla dove c'è il cursore), `⌃⌥C` call
  - trascrizione di file audio o video esistenti
  - chiudendo la finestra l'app resta nel Dock e le scorciatoie continuano a funzionare
- 🗣 **Chi parla**: nelle call la tua voce è etichettata **Io**, l'audio in arrivo **Cliente**, con l'orario di ogni battuta (nomi modificabili in `motore.py`)
- 💬 **Vista conversazione**: ogni battuta in una nuvoletta, arancio per te e azzurro per il cliente, modificabile direttamente
- 🗂 **Archivio** con ricerca, filtri, modifica ed eliminazione (anche su `http://127.0.0.1:8765`)
- 🤖 **Server MCP** per Claude Code: elencare, cercare, leggere, correggere le trascrizioni e salvare note (es. riassunti delle call)

Esempio di call trascritta:

```
**Io** [00:00]: Buongiorno, le ho mandato il preventivo ieri.

**Cliente** [00:03]: Perfetto, lo guardo e le rispondo entro venerdì.
```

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

Lo script crea l'ambiente Python, `~/Applications/Trascrittore.app` (con icona, cercabile da Spotlight) e registra il server MCP `trascrittore` in Claude Code (se `claude` è installato).

Al primo avvio macOS chiederà i permessi **Microfono**, **Registrazione schermo e audio di sistema** (solo audio delle call), **Accessibilità** e **Monitoraggio input** (scorciatoie e incolla automatico). Per le call usa le cuffie: altrimenti il microfono sente anche il cliente dalle casse.

### Audio delle videocall

Nessuna configurazione: l'app cattura da sola l'audio di sistema (Meet, Zoom, Teams…) con ScreenCaptureKit. Alla prima call macOS chiede il permesso **Registrazione schermo e audio di sistema** per Trascrittore: concedilo e riapri l'app. Serve Xcode o i Command Line Tools (`xcode-select --install`) per compilare il piccolo modulo Swift durante l'installazione.

## Uso con Claude Code

Dopo l'installazione, in Claude Code puoi chiedere ad esempio:

> riassumi l'ultima call e salva il riassunto come nota

> cerca nelle trascrizioni dove ho parlato del preventivo con il cliente

> correggi "retineorali" in "reti neurali" nell'ultima call

> dall'ultima call fammi l'elenco delle cose da fare e preparami la mail di riepilogo

Il server viene caricato all'avvio di una sessione di Claude Code: apri una sessione nuova dopo l'installazione. Per controllare che sia attivo: `claude mcp list` (deve comparire `trascrittore: ✔ Connected`).

Strumenti MCP: `elenca_trascrizioni`, `cerca_trascrizioni`, `leggi_trascrizione`, `modifica_trascrizione`, `crea_nota`.

Registrazione manuale:

```bash
claude mcp add trascrittore -s user -- "$PWD/.venv/bin/python" "$PWD/mcp_server.py"
```

## File

| File | Cosa fa |
|---|---|
| `app.py` | app con finestra, scorciatoie, avvio archivio |
| `motore.py` | registrazione e trascrizione con Voxtral |
| `archivio.py` | lettura/scrittura delle trascrizioni `.md` |
| `web.py` + `archivio.html` | interfaccia archivio |
| `audio_sistema.swift` | cattura dell'audio in arrivo (ScreenCaptureKit) |
| `icona/` | icona dell'app |
| `mcp_server.py` | server MCP per Claude Code |
| `installa.sh` | installazione completa |

Licenza MIT.
