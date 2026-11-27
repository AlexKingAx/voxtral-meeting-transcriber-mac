"""Finestra nativa macOS per l'archivio (niente browser). Avviata dal menu dell'app."""

import sys

import webview

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"

webview.create_window("Trascrizioni", URL, width=1100, height=720, min_size=(700, 450))
webview.start()
