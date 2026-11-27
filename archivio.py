"""Archivio delle trascrizioni: un file .md per trascrizione (+ .wav opzionale) in ~/Documents/Trascrizioni.

Usato dall'app, dall'interfaccia web e dal server MCP, cosi' tutti vedono gli stessi file.
"""

import re
from datetime import datetime
from pathlib import Path

CARTELLA = Path.home() / "Documents" / "Trascrizioni"
CARTELLA.mkdir(parents=True, exist_ok=True)

_ID_VALIDO = re.compile(r"^[\w\-. ]+$")


def _percorso(id_: str) -> Path:
    if not _ID_VALIDO.match(id_) or ".." in id_:
        raise ValueError(f"id non valido: {id_}")
    return CARTELLA / f"{id_}.md"


def _titolo(testo: str, id_: str) -> str:
    for riga in testo.splitlines():
        if riga.startswith("# "):
            return riga[2:].strip()
    return id_


def _corpo(testo: str) -> str:
    righe = testo.splitlines()
    if righe and righe[0].startswith("# "):
        righe = righe[1:]
    return "\n".join(righe).strip()


def _scheda(p: Path) -> dict:
    testo = p.read_text(encoding="utf-8")
    id_ = p.stem
    tipo = id_.split("_", 1)[0] if "_" in id_ else "file"
    return {
        "id": id_,
        "titolo": _titolo(testo, id_),
        "tipo": tipo,
        "modificato": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes"),
        "audio": p.with_suffix(".wav").exists(),
        "anteprima": _corpo(testo)[:160],
    }


def elenca() -> list[dict]:
    return sorted((_scheda(p) for p in CARTELLA.glob("*.md")), key=lambda s: s["modificato"], reverse=True)


def leggi(id_: str) -> dict:
    p = _percorso(id_)
    testo = p.read_text(encoding="utf-8")
    return {**_scheda(p), "testo": _corpo(testo)}


def salva(id_: str, titolo: str, testo: str) -> dict:
    p = _percorso(id_)
    p.write_text(f"# {titolo.strip() or id_}\n\n{testo.strip()}\n", encoding="utf-8")
    return leggi(id_)


def crea(tipo: str, testo: str, titolo: str | None = None) -> str:
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    id_ = f"{tipo}_{stamp}"
    nomi = {"call": "Call", "dettatura": "Dettatura"}
    salva(id_, titolo or f"{nomi.get(tipo, tipo.title())} del {stamp[:10]} {stamp[11:].replace('-', ':')}", testo)
    return id_


def elimina(id_: str) -> None:
    p = _percorso(id_)
    p.unlink(missing_ok=True)
    p.with_suffix(".wav").unlink(missing_ok=True)


def cerca(query: str) -> list[dict]:
    q = query.lower()
    risultati = []
    for s in elenca():
        testo = leggi(s["id"])["testo"]
        pos = testo.lower().find(q)
        if pos >= 0 or q in s["titolo"].lower():
            inizio = max(0, pos - 80)
            risultati.append({**s, "estratto": testo[inizio:pos + 160] if pos >= 0 else s["anteprima"]})
    return risultati


def audio(id_: str) -> Path | None:
    p = _percorso(id_).with_suffix(".wav")
    return p if p.exists() else None
