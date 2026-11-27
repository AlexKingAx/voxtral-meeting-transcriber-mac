"""Server MCP standard (stdio) per leggere, cercare e modificare le trascrizioni.
Funziona con qualsiasi client MCP: Claude Code, LM Studio, ecc. / Works with any MCP client.

Non carica il modello audio: legge solo i file .md dell'archivio, quindi pesa pochi MB.
Registrazione:  claude mcp add trascrittore -s user -- <venv>/bin/python <repo>/mcp_server.py
"""

from mcp.server.mcpserver import MCPServer

import archivio

mcp = MCPServer(
    "trascrittore",
    instructions="Trascrittore: local archive of call, dictation and audio-file transcripts made with Voxtral. "
                 "In calls, 'Me'/'Io' is the Mac owner and 'Client'/'Cliente' is the other side.",
)


@mcp.tool()
def elenca_trascrizioni(tipo: str = "", limite: int = 20) -> list[dict]:
    """List the most recent transcripts (elenca). tipo: '' (all), 'call', 'dettatura' (dictation), 'file' or 'nota' (note)."""
    voci = [v for v in archivio.elenca() if not tipo or v["tipo"] == tipo]
    return voci[:limite]


@mcp.tool()
def cerca_trascrizioni(query: str) -> list[dict]:
    """Search text in the title and content of all transcripts (cerca)."""
    return archivio.cerca(query)


@mcp.tool()
def leggi_trascrizione(id: str) -> dict:
    """Return the title and full text of a transcript by its id (leggi)."""
    return archivio.leggi(id)


@mcp.tool()
def modifica_trascrizione(id: str, testo: str, titolo: str = "") -> dict:
    """Replace the text (and optionally the title) of an existing transcript (modifica)."""
    attuale = archivio.leggi(id)
    return archivio.salva(id, titolo or attuale["titolo"], testo)


@mcp.tool()
def crea_nota(testo: str, titolo: str = "") -> str:
    """Save a new text in the archive, e.g. a call summary (crea nota). Returns its id."""
    return archivio.crea("nota", testo, titolo or None)


if __name__ == "__main__":
    mcp.run()
