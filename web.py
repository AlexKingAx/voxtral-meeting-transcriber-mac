"""Archivio web locale: elenco, ricerca, modifica, eliminazione e ascolto delle trascrizioni."""

import logging
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file

import archivio

app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)
PAGINA = Path(__file__).with_name("archivio.html")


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
    return jsonify({**MOTORE.dispositivi_attuali(),
                    "registrazione": MOTORE.modo if MOTORE.in_registrazione else None})


TOGGLE = None  # funzione dell'app che avvia/ferma una registrazione
APP = None     # l'app, per stato, importazione file ed uscita


@app.get("/api/livelli")
def livelli():
    if MOTORE is None:
        return jsonify({"voce": 0, "ascolto": 0, "registrazione": None, "stato": "Pronto"})
    return jsonify({**MOTORE.livelli(), "registrazione": MOTORE.modo if MOTORE.in_registrazione else None,
                    "stato": APP.messaggio if APP else ""})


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
    avvia(8765)
