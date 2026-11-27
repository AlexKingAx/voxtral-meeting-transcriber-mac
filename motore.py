"""Registrazione audio e trascrizione locale con Voxtral (MLX)."""

import subprocess
import threading
from pathlib import Path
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
# Programma che cattura l'audio di sistema (ScreenCaptureKit): niente BlackHole ne' configurazioni audio
CATTURA_SISTEMA = Path(__file__).with_name("audio_sistema")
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

    def dispositivi_attuali(self) -> dict:
        """Rilegge da macOS microfono e uscita scelti ADESSO (PortAudio li memorizza all'avvio)."""
        if not self.in_registrazione:  # non si puo' reinizializzare mentre registra
            sd._terminate()
            sd._initialize()
        return {
            "microfono": sd.query_devices(None, "input")["name"],
            "uscita": sd.query_devices(None, "output")["name"],
        }

    def livelli(self) -> dict:
        """Volume attuale (0-1) di voce e audio in arrivo, per i grafici. Zero se non registra."""
        if not self.in_registrazione:
            return {"voce": 0.0, "ascolto": 0.0}
        vals = []
        for buf, _ in self.blocchi:
            ultimi = buf[-3:]
            vals.append(float(np.sqrt(np.mean(np.concatenate(ultimi) ** 2))) if ultimi else 0.0)
        return {"voce": vals[0], "ascolto": vals[1] if len(vals) > 1 else 0.0}

    def avvia(self, modo):
        # Microfono attuale del Mac; nelle call anche l'audio di sistema, da qualunque uscita (cuffie, altoparlanti...).
        self.modo, self.stream, self.blocchi = modo, [], []
        disp = self.dispositivi_attuali()
        info = sd.query_devices(None, "input")
        buf, rate = [], int(info["default_samplerate"])
        s = sd.InputStream(samplerate=rate, channels=int(info["max_input_channels"]),
                           callback=lambda data, *_, b=buf: b.append(data.copy()))
        s.start()
        self.stream.append(s)
        self.blocchi.append((buf, rate))
        self.processo = None
        if modo == "call":
            sys_buf = []
            self.processo = subprocess.Popen([str(CATTURA_SISTEMA)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            threading.Thread(target=self._leggi_sistema, args=(self.processo, sys_buf), daemon=True).start()
            self.blocchi.append((sys_buf, 16000))
        self.on_stato(f"● Registro {modo} · 🎙 {disp['microfono']}")

    def _leggi_sistema(self, proc, buf):
        resto = b""
        while chunk := proc.stdout.read(6400):
            dati = resto + chunk
            n = len(dati) // 4 * 4
            resto = dati[n:]
            buf.append(np.frombuffer(dati[:n], dtype=np.float32).reshape(-1, 1))
        if proc.wait() not in (0, -15):
            errore = proc.stderr.read().decode(errors="ignore").strip()
            self.on_stato("Audio di sistema non disponibile: " + errore[:80])

    def ferma(self, on_fatto):
        """Ferma e trascrive in background. on_fatto(modo, testo, id)."""
        for s in self.stream:
            s.stop()
            s.close()
        if self.processo:
            self.processo.terminate()
            self.processo.wait(timeout=5)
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
