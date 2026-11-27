"""Trascrittore: app con finestra (nel Dock) + scorciatoie globali.

Ctrl+Alt+D  dettatura (incolla il testo dove c'e' il cursore e lo salva in archivio)
Ctrl+Alt+C  call (la tua voce + audio in arrivo, salvata in archivio con Io / Cliente)
Chiudere la finestra la riduce nel Dock: le scorciatoie restano attive. Cmd+Q per uscire.
"""

import subprocess
import threading

import pyperclip
import webview
from pynput import keyboard

import archivio
import web
from motore import Motore

PORTA = 8765
URL = f"http://127.0.0.1:{PORTA}"


def notifica(titolo, testo):
    testo = testo.replace('"', "'")[:150]
    subprocess.run(["osascript", "-e", f'display notification "{testo}" with title "{titolo}"'])


class App:
    def __init__(self):
        self.motore = Motore(on_stato=self.stato)
        self.messaggio = "Pronto"
        self.dalla_finestra = False
        self.esci = False

    def stato(self, msg):
        self.messaggio = msg

    def toggle(self, modo, dalla_finestra=False):
        if not self.motore.in_registrazione:
            self.dalla_finestra = dalla_finestra
            self.motore.avvia(modo)
        elif self.motore.modo == modo:
            self.motore.ferma(self.fatto)

    def fatto(self, modo, testo, id_):
        if modo == "dettatura":
            pyperclip.copy(testo)
            if not self.dalla_finestra:  # dal pulsante non incollo: finirebbe nella finestra stessa
                k = keyboard.Controller()
                with k.pressed(keyboard.Key.cmd):
                    k.tap("v")
        else:
            notifica("Call trascritta", testo or "(nessun parlato)")

    def importa(self):
        script = 'POSIX path of (choose file with prompt "Scegli un file audio o video da trascrivere")'
        percorso = subprocess.run(["osascript", "-e", script], capture_output=True, text=True).stdout.strip()
        if not percorso:
            return

        def lavora():
            self.stato("Trascrivo file...")
            testo = self.motore.trascrivi_file(percorso)
            nome = percorso.rsplit("/", 1)[-1]
            archivio.crea("file", testo, titolo=nome)
            self.stato("Pronto")
            notifica("File trascritto", nome)

        threading.Thread(target=lavora, daemon=True).start()

    def avvia(self):
        web.APP = self
        threading.Thread(target=web.avvia, args=(PORTA, self.motore, self.toggle), daemon=True).start()
        keyboard.GlobalHotKeys({
            "<ctrl>+<alt>+d": lambda: self.toggle("dettatura"),
            "<ctrl>+<alt>+c": lambda: self.toggle("call"),
        }).start()

        finestra = webview.create_window("Trascrittore", URL, width=1100, height=740, min_size=(720, 480))

        def chiusura():
            # ⌘Q o "Esci" dal Dock: esci davvero. Pulsante rosso della finestra: riduci nel Dock.
            from AppKit import NSApp, NSAppleEventManager, NSEventTypeKeyDown, NSEventModifierFlagCommand
            evento = NSApp.currentEvent()
            cmd_q = (evento is not None and evento.type() == NSEventTypeKeyDown
                     and evento.modifierFlags() & NSEventModifierFlagCommand
                     and (evento.charactersIgnoringModifiers() or "").lower() == "q")
            if self.esci or cmd_q or NSAppleEventManager.sharedAppleEventManager().currentAppleEvent():
                return True
            finestra.minimize()  # resta nel Dock: un clic sull'icona la riapre
            return False

        finestra.events.closing += chiusura
        webview.start()


if __name__ == "__main__":
    App().avvia()
