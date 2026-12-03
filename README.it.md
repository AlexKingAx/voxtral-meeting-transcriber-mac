# Trascrittore — trascrizione locale di call per Mac con Voxtral

[English](README.md) · **Italiano**

Trascrizione **100% locale** su Mac Apple Silicon di dettature, videocall e file audio, con il modello open di Mistral **Voxtral Mini 4B Realtime** (feb. 2026) via [MLX](https://github.com/Blaizzy/mlx-audio). Nessun audio lascia il Mac.

![Vista conversazione: ogni battuta in una nuvoletta, arancio per te e azzurro per il cliente](docs/screenshots/conversazione.png)

- 🪟 **App Trascrittore** con icona nel Dock: la trovi cercando "Trascrittore" con Spotlight (⌘ Spazio)
  - pulsanti **Dettatura** e **Registra call** con grafici audio in tempo reale (Io / Cliente)
  - scorciatoie globali da qualsiasi app: `⌃⌥D` dettatura (incolla dove c'è il cursore), `⌃⌥C` call
  - trascrizione di file audio o video esistenti
  - chiudendo la finestra l'app resta nel Dock e le scorciatoie continuano a funzionare
- ⚡ **Trascrizione in diretta**: mentre registri, ogni frase compare pochi secondi dopo la pausa che la chiude, così allo stop resta solo l'ultima (disattivabile dalla finestra)
- 🗣 **Chi parla**: nelle call la tua voce è etichettata **Io**, l'audio in arrivo **Cliente**, con l'orario di ogni battuta
- 💬 **Vista conversazione**: ogni battuta in una nuvoletta, arancio per te e azzurro per il cliente, modificabile direttamente
- 🗂 **Archivio** con ricerca, filtri, modifica ed eliminazione (anche su `http://127.0.0.1:8765`, o su un'altra porta libera se è occupata)
- 🌐 **Interfaccia in italiano e inglese**: segue la lingua di sistema di macOS, modificabile dall'app
- 🤖 **Server MCP standard** per Claude Code, LM Studio o qualsiasi client MCP: elencare, cercare, leggere, correggere le trascrizioni e salvare note (es. riassunti delle call)

Esempio di call trascritta:

```
**Io** [00:00]: Buongiorno, le ho mandato il preventivo ieri.

**Cliente** [00:03]: Perfetto, lo guardo e le rispondo entro venerdì.
```

## Screenshot

| Registrazione di una call (grafici in tempo reale per te e il cliente) | Modalità scura |
|---|---|
| ![Registrazione di una call con i grafici audio](docs/screenshots/recording.png) | ![Vista conversazione in modalità scura](docs/screenshots/conversation-dark.png) |

*Gli screenshot usano conversazioni dimostrative inventate.*

## Leggero

- Il modello (~4 GB di RAM, ~2,5 GB su disco) si carica **solo al primo uso** e si libera dopo 10 minuti di inattività.
- L'audio delle call **non viene conservato** (attivabile con `SALVA_AUDIO_CALL` in `motore.py`).
- Il server MCP non carica il modello: legge solo i file di testo.
- Le trascrizioni sono semplici `.md` in `~/Documents/Trascrizioni`.

## Privacy

- **Audio e trascrizioni non lasciano mai il Mac.** La trascrizione gira interamente sulla GPU Apple Silicon.
- **L'unica connessione** è il download del modello da Hugging Face, una sola volta, alla prima trascrizione. Dopo l'app funziona completamente offline (`HF_HUB_OFFLINE` si attiva da solo quando il modello è già scaricato, e la telemetria è disattivata).
- **Il server dell'archivio** ascolta solo su `127.0.0.1` e risponde solo alla finestra dell'app: le richieste da siti web aperti nel browser (e i trucchi di DNS rebinding) vengono rifiutate.
- **Nessun account, nessuna statistica, nessun cloud.** Le trascrizioni sono semplici file in `~/Documents/Trascrizioni`.
- **Claude Code / MCP è facoltativo:** quando chiedi a Claude Code di leggere una trascrizione, quel testo viene inviato al modello Claude come qualsiasi altro messaggio. Se non lo vuoi, non usare il server MCP (lo togli con `claude mcp remove trascrittore -s user`).

## Testato su

| | |
|---|---|
| Mac | MacBook Pro, Apple **M5**, **24 GB** di RAM |
| Sistema | macOS 26.5 |
| Python | 3.12 (con `uv`) |
| Modello | `mlx-community/Voxtral-Mini-4B-Realtime-2602-4bit` |
| Memoria durante la trascrizione | ~4 GB |
| Velocità | una frase di 5 secondi viene trascritta in circa 3–5 s |

Dovrebbe funzionare su qualsiasi Mac Apple Silicon (M1 o successivo) con almeno 16 GB di RAM, ma è stato provato solo sulla configurazione qui sopra.

## Installazione

Requisiti: Mac Apple Silicon, [Homebrew](https://brew.sh), `uv` (`brew install uv`), Xcode o i Command Line Tools (`xcode-select --install`) per compilare il piccolo modulo Swift.

```bash
git clone https://github.com/AlexKingAx/voxtral-meeting-transcriber-mac.git
cd voxtral-meeting-transcriber-mac
./installa.sh
```

Lo script crea l'ambiente Python, `~/Applications/Trascrittore.app` (con icona, cercabile da Spotlight) e registra il server MCP `trascrittore` in Claude Code (se `claude` è installato).

Al primo avvio macOS chiederà i permessi **Microfono**, **Registrazione schermo e audio di sistema** (solo audio delle call), **Accessibilità** e **Monitoraggio input** (scorciatoie e incolla automatico). Per le call usa le cuffie: altrimenti il microfono sente anche il cliente dalle casse.

### Audio delle videocall

Nessuna configurazione: l'app cattura da sola tutto quello che il Mac riproduce (Meet, Zoom, Teams e anche le chiamate dell'iPhone a cui rispondi dal Mac) con un tap audio di Core Audio, con ScreenCaptureKit come riserva. Alla prima call macOS chiede il permesso **Registrazione schermo e audio di sistema** per Trascrittore: concedilo e riapri l'app.

### Microfono

L'app usa il microfono scelto in macOS. Nella finestra puoi sceglierne un altro e premere **Prova** per vedere quanto ti sente. La scelta resta salvata.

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

## Uso con qualsiasi client MCP (LM Studio, modelli locali…)

Il server MCP è un server **stdio** standard: funziona con qualsiasi app che supporta MCP, non solo con Claude Code. Il Trascrittore non contiene e non dipende da nessun modello linguistico: quale modello legge le trascrizioni lo decide il programma che colleghi.

Per la privacy completa collegalo a un'app con un **modello locale** (per esempio LM Studio con un modello Qwen leggero): così le trascrizioni non lasciano mai il Mac, nemmeno quando vengono riassunte.

La maggior parte dei client (il `mcp.json` di LM Studio, Cursor, Claude Desktop…) usa questo formato; sostituisci il percorso con quello in cui hai clonato la repo:

```json
{
  "mcpServers": {
    "trascrittore": {
      "command": "/percorso/voxtral-meeting-transcriber-mac/.venv/bin/python",
      "args": ["/percorso/voxtral-meeting-transcriber-mac/mcp_server.py"]
    }
  }
}
```

Poi basta chiedere al modello, per esempio: *"leggi la mia ultima call e fammi l'elenco delle cose da fare"*.

## Impostazioni

| Impostazione | Dove |
|---|---|
| Lingua dell'interfaccia | menu lingua in basso a sinistra nella finestra (predefinita: sistema) |
| Microfono | menu sotto i grafici audio |
| Trascrizione in diretta | casella "Trascrizione in diretta mentre registri" (predefinita: attiva; tiene il modello in memoria durante la registrazione) |
| Conservare l'audio delle call | `SALVA_AUDIO_CALL` in `motore.py` |
| Minuti prima di liberare il modello | `MINUTI_PRIMA_DI_LIBERARE` in `motore.py` |
| Etichette di chi parla | `me` / `client` in `lingua.py` |

## File

| File | Cosa fa |
|---|---|
| `app.py` | app con finestra, scorciatoie, avvio archivio |
| `motore.py` | registrazione e trascrizione con Voxtral |
| `archivio.py` | lettura/scrittura delle trascrizioni `.md` |
| `lingua.py` | testi in italiano e inglese |
| `web.py` + `archivio.html` | interfaccia archivio |
| `audio_sistema.swift` | cattura dell'audio in arrivo (tap di Core Audio, riserva ScreenCaptureKit) |
| `icona/` | icona dell'app |
| `mcp_server.py` | server MCP per Claude Code |
| `installa.sh` | installazione completa |

Licenza MIT.
