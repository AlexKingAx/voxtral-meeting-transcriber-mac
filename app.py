"""Trascrittore: app nella barra dei menu + archivio web su http://127.0.0.1:8765

Ctrl+Alt+D  dettatura (incolla il testo dove c'e' il cursore e lo salva in archivio)
Ctrl+Alt+C  call (microfono + audio di sistema, salvata in archivio)
"""

import subprocess
import sys
import threading
from pathlib import Path
import webbrowser

import pyperclip
import rumps
from pynput import keyboard

import archivio
import web
from motore import Motore

PORTA = 8765
URL = f"http://127.0.0.1:{PORTA}"


class App(rumps.App):
    def __init__(self):
        super().__init__("🎙", quit_button=None)
        self.motore = Motore(on_stato=self.stato)
        self.voce_stato = rumps.MenuItem("Avvio...")
        self.voce_dett = rumps.MenuItem("Dettatura  (⌃⌥D)", callback=lambda _: self.toggle("dettatura"))
        self.voce_call = rumps.MenuItem("Registra call  (⌃⌥C)", callback=lambda _: self.toggle("call"))
        self.menu = [
            self.voce_stato, None,
            self.voce_dett, self.voce_call,
            rumps.MenuItem("Trascrivi file audio...", callback=self.importa), None,
            rumps.MenuItem("Apri archivio", callback=lambda _: self.apri_finestra()),
            rumps.MenuItem("Apri archivio nel browser", callback=lambda _: webbrowser.open(URL)),
            rumps.MenuItem("Apri cartella", callback=lambda _: subprocess.run(["open", archivio.CARTELLA])),
            None, rumps.MenuItem("Esci", callback=rumps.quit_application),
        ]
        self.stato("Pronto (il modello si carica al primo uso)")
        threading.Thread(target=web.avvia, args=(PORTA, self.motore, self.toggle), daemon=True).start()
        keyboard.GlobalHotKeys({
            "<ctrl>+<alt>+d": lambda: self.toggle("dettatura"),
            "<ctrl>+<alt>+c": lambda: self.toggle("call"),
        }).start()
        self.finestra = None
        threading.Timer(1.5, self.apri_finestra).start()  # all'apertura dell'app mostra subito l'archivio

    def apri_finestra(self):
        """Archivio in una finestra nativa (processo separato: la barra dei menu resta reattiva)."""
        if self.finestra and self.finestra.poll() is None:
            return
        self.finestra = subprocess.Popen([sys.executable, str(Path(__file__).with_name("finestra.py")), URL])

    def stato(self, msg):
        self.voce_stato.title = msg
        self.title = "🔴" if msg.startswith("●") else ("⏳" if msg.startswith(("Trascrivo", "Caric")) else "🎙")

    def toggle(self, modo, dalla_finestra=False):
        if not self.motore.in_registrazione:
            self.dalla_finestra = dalla_finestra
            self.motore.avvia(modo)
        elif self.motore.modo == modo:
            self.motore.ferma(self.fatto)

    def fatto(self, modo, testo, id_):
        # Dettatura dal pulsante: niente incolla automatico (finirebbe nella finestra), resta in archivio + appunti
        if modo == "dettatura" and getattr(self, "dalla_finestra", False):
            pyperclip.copy(testo)
        elif modo == "dettatura":
            pyperclip.copy(testo)
            k = keyboard.Controller()
            with k.pressed(keyboard.Key.cmd):
                k.tap("v")
        else:
            rumps.notification("Call trascritta", "", testo[:120] or "(nessun parlato)")

    def importa(self, _):
        script = 'POSIX path of (choose file with prompt "Scegli un file audio o video da trascrivere")'
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        percorso = r.stdout.strip()
        if not percorso:
            return

        def lavora():
            self.stato("Trascrivo file...")
            testo = self.motore.trascrivi_file(percorso)
            nome = percorso.rsplit("/", 1)[-1]
            archivio.crea("file", testo, titolo=nome)
            self.stato("Pronto")
            rumps.notification("File trascritto", nome, testo[:120])

        threading.Thread(target=lavora, daemon=True).start()


if __name__ == "__main__":
    App().run()
