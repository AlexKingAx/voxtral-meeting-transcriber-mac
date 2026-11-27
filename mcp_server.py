"""Server MCP per leggere, cercare e modificare le trascrizioni da Claude Code.

Non carica il modello audio: legge solo i file .md dell'archivio, quindi pesa pochi MB.
Registrazione:  claude mcp add trascrittore -s user -- <venv>/bin/python <repo>/mcp_server.py
"""

from mcp.server.mcpserver import MCPServer

import archivio

mcp = MCPServer(
    "trascrittore",
    instructions="Trascrittore: archivio locale delle trascrizioni di call, dettature e file audio fatte con Voxtral.",
)


@mcp.tool()
def elenca_trascrizioni(tipo: str = "", limite: int = 20) -> list[dict]:
    """Elenca le trascrizioni piu' recenti. tipo: '', 'call', 'dettatura' o 'file'."""
    voci = [v for v in archivio.elenca() if not tipo or v["tipo"] == tipo]
    return voci[:limite]


@mcp.tool()
def cerca_trascrizioni(query: str) -> list[dict]:
    """Cerca un testo nel titolo e nel contenuto di tutte le trascrizioni."""
    return archivio.cerca(query)


@mcp.tool()
def leggi_trascrizione(id: str) -> dict:
    """Restituisce titolo e testo completo di una trascrizione dato il suo id."""
    return archivio.leggi(id)


@mcp.tool()
def modifica_trascrizione(id: str, testo: str, titolo: str = "") -> dict:
    """Sostituisce il testo (e opzionalmente il titolo) di una trascrizione esistente."""
    attuale = archivio.leggi(id)
    return archivio.salva(id, titolo or attuale["titolo"], testo)


@mcp.tool()
def crea_nota(testo: str, titolo: str = "") -> str:
    """Salva un nuovo testo nell'archivio (es. il riassunto di una call). Restituisce l'id."""
    return archivio.crea("nota", testo, titolo or None)


if __name__ == "__main__":
    mcp.run()
