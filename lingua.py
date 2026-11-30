"""Testi dell'app in inglese e italiano. Default: lingua di sistema di macOS (modificabile dall'app).

App texts in English and Italian. Default: macOS system language (can be changed in the app).
"""

import subprocess

LINGUE = {"en": "English", "it": "Italiano"}

TESTI = {
    "en": {
        "me": "Me",
        "client": "Client",
        "ready": "Ready",
        "ready_idle": "Ready (model resting)",
        "ready_first": "Ready (the model loads on first use)",
        "loading": "Loading model...",
        "recording": "● Recording {mode} · 🎙 {mic}",
        "transcribing": "Transcribing {sec}s...",
        "transcribing_file": "Transcribing file...",
        "system_unavailable": "System audio unavailable: {err}",
        "mode_call": "call",
        "mode_dettatura": "dictation",
        "title_call": "Call on {date} {time}",
        "title_dettatura": "Dictation on {date} {time}",
        "title_nota": "Note on {date} {time}",
        "title_file": "File on {date} {time}",
        "no_client_audio": "> ⚠️ No audio from the {client} side. Check the \"Screen & System Audio Recording\" "
                           "permission for Trascrittore.",
        "notif_call": "Call transcribed",
        "notif_file": "File transcribed",
        "no_speech": "(no speech)",
        "choose_file": "Choose an audio or video file to transcribe",
        "error": "⚠️ Error: {err} (details in ~/Library/Logs/Trascrittore.log)",
    },
    "it": {
        "me": "Io",
        "client": "Cliente",
        "ready": "Pronto",
        "ready_idle": "Pronto (modello a riposo)",
        "ready_first": "Pronto (il modello si carica al primo uso)",
        "loading": "Caricamento modello...",
        "recording": "● Registro {mode} · 🎙 {mic}",
        "transcribing": "Trascrivo {sec}s...",
        "transcribing_file": "Trascrivo file...",
        "system_unavailable": "Audio di sistema non disponibile: {err}",
        "mode_call": "call",
        "mode_dettatura": "dettatura",
        "title_call": "Call del {date} {time}",
        "title_dettatura": "Dettatura del {date} {time}",
        "title_nota": "Nota del {date} {time}",
        "title_file": "File del {date} {time}",
        "no_client_audio": "> ⚠️ Nessun audio dal lato {client}. Controlla il permesso \"Registrazione schermo "
                           "e audio di sistema\" per Trascrittore.",
        "notif_call": "Call trascritta",
        "notif_file": "File trascritto",
        "no_speech": "(nessun parlato)",
        "choose_file": "Scegli un file audio o video da trascrivere",
        "error": "⚠️ Errore: {err} (dettagli in ~/Library/Logs/Trascrittore.log)",
    },
}


def lingua_sistema() -> str:
    try:
        out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True).stdout
        prima = out.replace("(", "").replace('"', "").split(",")[0].strip()
        return prima[:2] if prima[:2] in LINGUE else "en"
    except OSError:
        return "en"


def lingua() -> str:
    """Lingua scelta nell'app, oppure quella di sistema."""
    from motore import leggi_impostazioni
    scelta = leggi_impostazioni().get("lingua", "")
    return scelta if scelta in LINGUE else lingua_sistema()


def t(chiave: str, **valori) -> str:
    testo = TESTI[lingua()].get(chiave) or TESTI["en"][chiave]
    return testo.format(**valori) if valori else testo


def titolo(tipo: str, stamp: str) -> str:
    """Titolo da 'YYYY-MM-DD_HH-MM-SS'."""
    return t(f"title_{tipo}", date=stamp[:10], time=stamp[11:].replace("-", ":"))
