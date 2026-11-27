"""Registrazione audio e trascrizione locale con Voxtral (MLX)."""

import threading
from datetime import datetime

import numpy as np
import sounddevice as sd
import soundfile as sf

import archivio

# Ultimo Voxtral con pesi scaricabili (feb. 2026), conversione 4 bit: ~4 GB di RAM.
# (Il repo "6bit" di mlx-community e' rotto: trascrive parole ripetute a caso.)
MODELLO = "mlx-community/Voxtral-Mini-4B-Realtime-2602-4bit"
# Ritardo di "ascolto": piu' alto = piu' preciso. Non trascriviamo in diretta, quindi lo alziamo.
RITARDO_MS = 2400
# Dispositivo che riceve l'audio della chiamata (via il Dispositivo con uscite multiple)
NOME_DISPOSITIVO_CALL = "BlackHole"
# Risparmio risorse: il modello (~4 GB) sta in RAM solo quando serve e si libera dopo questi minuti di inattivita'
MINUTI_PRIMA_DI_LIBERARE = 10
# Tenere il .wav delle call accanto alla trascrizione? (~2 MB al minuto)
SALVA_AUDIO_CALL = False


class Motore:
    def __init__(self, on_stato=print):
        self.on_stato = on_stato          # callback(messaggio) per aggiornare la UI
        self.model = None
        self._lock = threading.Lock()
        self.stream = None
        self.modo = None
        self.blocchi = []

    # --- modello -------------------------------------------------------
    def _carica(self):
        if self.model is None:
            from mlx_audio.stt.utils import load_model
            self.on_stato("Caricamento modello...")
            self.model = load_model(MODELLO)

    def _libera(self):
        with self._lock:
            if self.model is None or self.in_registrazione:
                return
            import gc
            import mlx.core as mx
            self.model = None
            gc.collect()
            mx.clear_cache()
            self.on_stato("Pronto (modello a riposo)")

    def trascrivi_file(self, percorso) -> str:
        with self._lock:
            if getattr(self, "_timer", None):
                self._timer.cancel()
            self._carica()
            testo = self.model.generate(str(percorso), transcription_delay_ms=RITARDO_MS).text.strip()
            self._timer = threading.Timer(MINUTI_PRIMA_DI_LIBERARE * 60, self._libera)
            self._timer.daemon = True
            self._timer.start()
            return testo

    # --- registrazione -------------------------------------------------
    @property
    def in_registrazione(self):
        return bool(self.stream)

    @staticmethod
    def _dispositivo(parte_nome):
        for i, d in enumerate(sd.query_devices()):
            if parte_nome.lower() in d["name"].lower() and d["max_input_channels"] > 0:
                return i
        return None

    def avvia(self, modo):
        # Dettatura: solo microfono. Call: microfono + BlackHole (audio della chiamata), mixati in software.
        dispositivi = [None]
        if modo == "call":
            bh = self._dispositivo(NOME_DISPOSITIVO_CALL)
            if bh is None:
                self.on_stato(f"'{NOME_DISPOSITIVO_CALL}' non trovato: registro solo il microfono")
            else:
                dispositivi.append(bh)
        self.modo, self.stream, self.blocchi = modo, [], []
        for dev in dispositivi:
            info = sd.query_devices(dev, "input")
            buf, rate = [], int(info["default_samplerate"])
            s = sd.InputStream(samplerate=rate, channels=int(info["max_input_channels"]), device=dev,
                               callback=lambda data, *_, b=buf: b.append(data.copy()))
            s.start()
            self.stream.append(s)
            self.blocchi.append((buf, rate))
        self.on_stato(f"● Registro {modo}")

    def ferma(self, on_fatto):
        """Ferma e trascrive in background. on_fatto(modo, testo, id)."""
        for s in self.stream:
            s.stop()
            s.close()
        self.stream = None
        args = (self.blocchi, self.modo, on_fatto)
        threading.Thread(target=self._elabora, args=args, daemon=True).start()

    def _elabora(self, sorgenti, modo, on_fatto):
        rate = 16000  # frequenza usata da Voxtral
        tracce = []
        for buf, r in sorgenti:
            if not buf:
                continue
            mono = np.concatenate(buf).mean(axis=1)
            n = int(len(mono) * rate / r)
            mono = np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono)
            picco = np.abs(mono).max()
            tracce.append(mono / picco if picco > 0.01 else mono)  # ogni sorgente a volume pieno
        if not tracce:
            self.on_stato("Pronto")
            return
        audio = np.zeros(max(len(t) for t in tracce))
        for t in tracce:
            audio[:len(t)] += t
        audio = audio / max(np.abs(audio).max(), 1e-9) * 0.9
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        wav = archivio.CARTELLA / f"{modo}_{stamp}.wav"
        sf.write(wav, audio, rate)
        self.on_stato(f"Trascrivo {len(audio) / rate:.0f}s...")
        testo = self.trascrivi_file(wav)

        if modo == "dettatura":
            wav.unlink()
            id_ = archivio.crea("dettatura", testo)
        else:
            if not SALVA_AUDIO_CALL:
                wav.unlink()
            id_ = f"call_{stamp}"
            archivio.salva(id_, f"Call del {stamp[:10]} {stamp[11:].replace('-', ':')}", testo)
        self.on_stato("Pronto")
        on_fatto(modo, testo, id_)
