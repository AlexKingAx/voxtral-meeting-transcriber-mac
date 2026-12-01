"""Archivio web locale: elenco, ricerca, modifica, eliminazione e ascolto delle trascrizioni."""

import logging
import os
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file

import archivio

app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)
PAGINA = Path(__file__).with_name("archivio.html")
PORTA = int(os.environ.get("TRASCRITTORE_PORTA", 8765))
CONSENTITI = {f"127.0.0.1:{PORTA}", f"localhost:{PORTA}"}


@app.before_request
def solo_app_locale():
    """Privacy: risponde solo alla finestra dell'app. Blocca siti web aperti nel browser che provino
    a leggere o comandare l'archivio (richieste da altre origini o DNS rebinding)."""
    origine = request.headers.get("Origin")
    if request.host not in CONSENTITI or (origine and origine.split("//", 1)[-1] not in CONSENTITI):
        abort(403)


@app.get("/")
def home():
    return send_file(PAGINA)


@app.get("/api/trascrizioni")
def lista():
    q = request.args.get("q", "").strip()
    return jsonify(archivio.cerca(q) if q else archivio.elenca())


@app.get("/api/trascrizioni/<id_>")
def dettaglio(id_):
    try:
        return jsonify(archivio.leggi(id_))
    except (FileNotFoundError, ValueError):
        abort(404)


@app.put("/api/trascrizioni/<id_>")
def aggiorna(id_):
    d = request.get_json()
    return jsonify(archivio.salva(id_, d.get("titolo", ""), d.get("testo", "")))


@app.delete("/api/trascrizioni/<id_>")
def cancella(id_):
    archivio.elimina(id_)
    return "", 204


@app.get("/api/trascrizioni/<id_>/audio")
def audio(id_):
    p = archivio.audio(id_)
    return send_file(p) if p else abort(404)


MOTORE = None


@app.get("/api/stato")
def stato():
    if MOTORE is None:
        from motore import Motore
        disp = Motore().dispositivi_attuali()
        return jsonify({**disp, "registrazione": None})
    return jsonify({**MOTORE.dispositivi_attuali(), "modello": MOTORE.model is not None,
                    "registrazione": MOTORE.modo if MOTORE.in_registrazione else None})


TOGGLE = None  # funzione dell'app che avvia/ferma una registrazione
APP = None     # l'app, per stato, importazione file ed uscita


@app.get("/api/livelli")
def livelli():
    if MOTORE is None:
        return jsonify({"voce": 0, "ascolto": 0, "registrazione": None, "stato": ""})
    return jsonify({**MOTORE.livelli(), "registrazione": MOTORE.modo if MOTORE.in_registrazione else None,
                    "stato": _traduci_stato(APP.messaggio) if APP else ""})


def _traduci_stato(msg):
    """Gli stati fissi (es. "Pronto") seguono la lingua attuale anche se scritti prima di cambiarla."""
    from lingua import TESTI, t
    for testi in TESTI.values():
        for chiave in ("ready", "ready_first", "ready_idle", "loading"):
            if msg == testi[chiave]:
                return t(chiave)
    return msg


@app.get("/api/lingua")
def leggi_lingua():
    from lingua import LINGUE, lingua, lingua_sistema
    from motore import leggi_impostazioni
    return jsonify({"lingua": lingua(), "scelta": leggi_impostazioni().get("lingua", ""),
                    "sistema": lingua_sistema(), "lingue": LINGUE})


@app.post("/api/lingua")
def scegli_lingua():
    from motore import salva_impostazioni
    salva_impostazioni(lingua=request.get_json().get("lingua", ""))
    return leggi_lingua()


@app.get("/api/diretta")
def diretta():
    from motore import diretta_attiva
    battute = MOTORE.live() if MOTORE and MOTORE.in_registrazione else []
    return jsonify({"attiva": diretta_attiva(), "battute": battute})


@app.post("/api/diretta")
def imposta_diretta():
    from motore import salva_impostazioni
    salva_impostazioni(diretta=bool(request.get_json().get("attiva", True)))
    return diretta()


@app.post("/api/microfono")
def scegli_microfono():
    from motore import salva_impostazioni
    salva_impostazioni(microfono=request.get_json().get("nome", ""))
    return jsonify(MOTORE.dispositivi_attuali())


@app.post("/api/prova_microfono")
def prova_microfono():
    return jsonify({"volume": MOTORE.prova_microfono(request.get_json().get("nome", ""))})


@app.post("/api/importa")
def importa():
    APP.importa()
    return "", 204


@app.post("/api/cartella")
def cartella():
    import subprocess
    subprocess.run(["open", archivio.CARTELLA])
    return "", 204


@app.post("/api/esci")
def esci():
    import os
    import threading
    threading.Timer(0.3, lambda: os._exit(0)).start()
    return "", 204


@app.post("/api/registra")
def registra():
    if TOGGLE is None:
        abort(503)
    TOGGLE(request.get_json()["modo"], dalla_finestra=True)
    return jsonify({"registrazione": MOTORE.modo if MOTORE.in_registrazione else None})


def avvia(porta, motore=None, toggle=None):
    global MOTORE, TOGGLE
    MOTORE, TOGGLE = motore, toggle
    app.run(host="127.0.0.1", port=porta, threaded=True)


if __name__ == "__main__":
    avvia(PORTA)
