"""Disegna l'icona di Trascrittore (1024x1024) e crea Trascrittore.icns.

Onda sonora con due colori (arancio = Io, azzurro = Cliente) su fondo scuro, con le righe di testo sotto.
Uso: python icona/crea_icona.py
"""

import subprocess
from pathlib import Path

from AppKit import (NSBezierPath, NSBitmapImageRep, NSColor, NSGradient, NSGraphicsContext,
                    NSImage, NSPNGFileType)
from Foundation import NSMakeRect

DIR = Path(__file__).parent
S = 1024


def colore(hex_, a=1.0):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, a)


img = NSImage.alloc().initWithSize_((S, S))
img.lockFocus()
NSGraphicsContext.currentContext().setShouldAntialias_(True)

# Fondo: quadrato arrotondato stile macOS, area utile 824px con margine
m, lato = 100, 824
fondo = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect(m, m, lato, lato), 185, 185)
NSGradient.alloc().initWithStartingColor_endingColor_(colore("2A2622"), colore("141210")).drawInBezierPath_angle_(fondo, -90)

# Onda: barre arrotondate, a sinistra arancio (Io), a destra azzurro (Cliente)
altezze = [0.18, 0.34, 0.58, 0.82, 0.5, 0.28, 0.44, 0.72, 0.92, 0.6, 0.36, 0.2]
n, larg, spazio = len(altezze), 34, 22
totale = n * larg + (n - 1) * spazio
x0, cy, hmax = (S - totale) / 2, 600, 330
for i, h in enumerate(altezze):
    alto = h * hmax
    barra = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(x0 + i * (larg + spazio), cy - alto / 2, larg, alto), larg / 2, larg / 2)
    (colore("F08A50") if i < n / 2 else colore("4A9FD8")).setFill()
    barra.fill()

# Righe di "testo trascritto" sotto l'onda
for j, (w, a) in enumerate([(520, 0.9), (420, 0.55)]):
    riga = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect((S - w) / 2, 330 - j * 62, w, 30), 15, 15)
    colore("ECE9E3", a).setFill()
    riga.fill()

img.unlockFocus()

png = DIR / "icona.png"
rep = NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation())
rep.representationUsingType_properties_(NSPNGFileType, None).writeToFile_atomically_(str(png), True)

iconset = DIR / "Trascrittore.iconset"
iconset.mkdir(exist_ok=True)
for dim in (16, 32, 128, 256, 512):
    for scala in (1, 2):
        nome = f"icon_{dim}x{dim}{'@2x' if scala == 2 else ''}.png"
        subprocess.run(["sips", "-z", str(dim * scala), str(dim * scala), str(png), "--out", str(iconset / nome)],
                       check=True, capture_output=True)
subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(DIR / "Trascrittore.icns")], check=True)
subprocess.run(["rm", "-rf", str(iconset)])
print("Creata", DIR / "Trascrittore.icns")
