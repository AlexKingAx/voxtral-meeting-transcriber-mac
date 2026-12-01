"""Registrazione audio e trascrizione locale con Voxtral (MLX)."""

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from datetime import datetime

import numpy as np
import sounddevice as sd
import soundfile as sf

import archivio
from lingua import t, titolo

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
# Etichette dei due lati della call: la tua voce (microfono) e l'audio in arrivo (sistema)
# (testi e nomi tradotti in lingua.py: "Me/Client" o "Io/Cliente" secondo la lingua dell'app)
RATE = 16000  # frequenza usata da Voxtral
# Impostazioni salvate (es. microfono scelto)
IMPOSTAZIONI = Path(os.environ.get("TRASCRITTORE_IMPOSTAZIONI",
                                  Path.home() / "Library" / "Application Support" / "Trascrittore" / "impostazioni.json"))


LOG = Path.home() / "Library" / "Logs" / "Trascrittore.log"


def registra_errore(e: BaseException):
    import traceback
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
        f.write("".join(traceback.format_exception(e)))


def diretta_attiva() -> bool:
    """Trascrizione in diretta durante la registrazione (default: attiva)."""
    return leggi_impostazioni().get("diretta", True)


def leggi_impostazioni() -> dict:
    try:
        return json.loads(IMPOSTAZIONI.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def salva_impostazioni(**valori):
    IMPOSTAZIONI.parent.mkdir(parents=True, exist_ok=True)
    IMPOSTAZIONI.write_text(json.dumps({**leggi_impostazioni(), **valori}, ensure_ascii=False))


class Traccia:
    """Audio di una sorgente a 16 kHz mono che cresce durante la registrazione (senza ricopiare tutto)."""

    def __init__(self):
        self.dati = np.zeros(RATE * 60, dtype=np.float32)
        self.n = 0
        self.picco = 0.0

    def aggiungi(self, x):
        if self.n + len(x) > len(self.dati):
            self.dati = np.concatenate([self.dati, np.zeros(max(len(x), len(self.dati)), dtype=np.float32)])
        self.dati[self.n: self.n + len(x)] = x
        self.n += len(x)
        if len(x):
            self.picco = max(self.picco, float(np.abs(x).max()))

    def audio(self, da=0):
        return self.dati[da: self.n]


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
            # Nessuna connessione esterna: se il modello e' gia' scaricato, Hugging Face non viene contattato
            # (senza questo, a ogni caricamento la libreria controllerebbe online se ci sono aggiornamenti).
            import os
            os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
            cache = Path.home() / ".cache" / "huggingface" / "hub" / ("models--" + MODELLO.replace("/", "--"))
            if (cache / "snapshots").exists():
                os.environ["HF_HUB_OFFLINE"] = "1"
                import huggingface_hub.constants as hf
                hf.HF_HUB_OFFLINE = True
            from mlx_audio.stt.utils import load_model
            self.on_stato(t("loading"))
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
            self.on_stato(t("ready_idle"))

    def trascrivi_file(self, percorso) -> str:
        """Trascrive un file audio o un array numpy a 16 kHz."""
        with self._lock:
            if getattr(self, "_timer", None):
                self._timer.cancel()
            self._carica()
            sorgente = percorso if isinstance(percorso, np.ndarray) else str(percorso)
            testo = self.model.generate(sorgente, transcription_delay_ms=RITARDO_MS).text.strip()
            self._timer = threading.Timer(MINUTI_PRIMA_DI_LIBERARE * 60, self._libera)
            self._timer.daemon = True
            self._timer.start()
            return testo

    # --- registrazione -------------------------------------------------
    @property
    def in_registrazione(self):
        return bool(self.stream)

    def dispositivi_attuali(self) -> dict:
        """Rilegge da macOS i dispositivi ADESSO (PortAudio li memorizza all'avvio) e il microfono scelto."""
        if not self.in_registrazione:  # non si puo' reinizializzare mentre registra
            sd._terminate()
            sd._initialize()
        scelto = leggi_impostazioni().get("microfono", "")
        idx = self.indice_microfono(scelto)
        return {
            "microfono": sd.query_devices(idx, "input")["name"],
            "scelto": scelto if idx is not None else "",
            "predefinito": sd.query_devices(None, "input")["name"],
            "microfoni": [d["name"] for d in sd.query_devices()
                          if d["max_input_channels"] > 0 and "blackhole" not in d["name"].lower()],
            "uscita": sd.query_devices(None, "output")["name"],
        }

    @staticmethod
    def indice_microfono(nome):
        """Indice del microfono scelto, o None = quello predefinito del Mac."""
        if not nome:
            return None
        for i, d in enumerate(sd.query_devices()):
            if d["name"] == nome and d["max_input_channels"] > 0:
                return i
        return None

    def prova_microfono(self, nome, secondi=1.5) -> float:
        """Registra un attimo dal microfono indicato e restituisce il volume (0-1)."""
        if self.in_registrazione:
            return -1
        idx = self.indice_microfono(nome)
        info = sd.query_devices(idx, "input")
        dati = sd.rec(int(secondi * info["default_samplerate"]), samplerate=info["default_samplerate"],
                      channels=1, device=idx, blocking=True)
        return float(np.percentile(np.abs(dati), 99))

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
        mic = self.indice_microfono(leggi_impostazioni().get("microfono", ""))
        info = sd.query_devices(mic, "input")
        buf, rate = [], int(info["default_samplerate"])
        s = sd.InputStream(samplerate=rate, channels=int(info["max_input_channels"]), device=mic,
                           callback=lambda data, *_, b=buf: b.append(data.copy()))
        s.start()
        self.t0 = time.monotonic()  # inizio della traccia microfono: riferimento per allineare l'audio del cliente
        self.stream.append(s)
        self.blocchi.append((buf, rate))
        self.processo = None
        if modo == "call":
            sys_buf = []
            self.processo = subprocess.Popen([str(CATTURA_SISTEMA)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self._lettore = threading.Thread(target=self._leggi_sistema, args=(self.processo, sys_buf), daemon=True)
            self._lettore.start()
            self.blocchi.append((sys_buf, 16000))
        self.on_stato(t("recording", mode=t(f"mode_{modo}"), mic=disp["microfono"]))
        self._avvia_live()

    def _avvia_live(self):
        """Trascrizione "a frasi" mentre si registra (se attiva nelle impostazioni)."""
        self.tracce = [Traccia() for _ in self.blocchi]
        self.consumati = [0 for _ in self.blocchi]
        self.punto = [0.0 for _ in self.blocchi]   # secondi gia' trascritti per sorgente
        self.battute = []                            # (secondi, chi, testo)
        self._live = threading.Thread(target=self._sicuro, args=(self._ciclo_live,), daemon=True)
        self._live.start()

    def _ciclo_live(self):
        while self.in_registrazione:
            if diretta_attiva():
                self._passo_live(finale=False)
            time.sleep(1.0)

    def _aggiorna_tracce(self):
        """Converte a 16 kHz mono i blocchi arrivati dall'ultima volta."""
        for i, (buf, r) in enumerate(self.blocchi):
            nuovi = buf[self.consumati[i]:]
            self.consumati[i] += len(nuovi)
            for x in nuovi:
                mono = x.mean(axis=1) if x.ndim > 1 else x
                if r != RATE and len(mono) > 1:
                    n = max(1, int(round(len(mono) * RATE / r)))
                    mono = np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono)
                self.tracce[i].aggiungi(mono.astype(np.float32))

    def _passo_live(self, finale):
        """Trascrive le frasi concluse (seguite da una pausa). Con finale=True trascrive tutto il resto."""
        self._aggiorna_tracce()
        for chi, traccia in enumerate(self.tracce):
            inizio = int(self.punto[chi] * RATE)
            coda = traccia.audio(inizio)
            durata = len(coda) / RATE
            if durata < 0.5:
                continue
            norm = coda / traccia.picco * 0.9 if traccia.picco > 0.01 else coda
            segmenti = self._segmenti_parlato(norm)
            if finale and not segmenti and traccia.picco > 0.001 and not any(b[1] == chi for b in self.battute):
                # voce troppo vicina al rumore: trascrivo tutto (meglio un orario impreciso che perdere frasi)
                segmenti = [(i, min(i + 30, durata)) for i in range(0, int(durata) + 1, 30)]
            avanzato = None
            for a, b in segmenti:
                if not finale and b > durata - 1.0:
                    break  # frase ancora in corso: aspetto la pausa
                testo = self.trascrivi_file(norm[int(a * RATE): int(b * RATE)])
                if any(c.isalnum() for c in testo):  # scarta pezzi solo di rumore (es. ".")
                    self.battute.append((self.punto[chi] + a, chi, testo))
                avanzato = b
            if avanzato is not None:
                self.punto[chi] += min(avanzato, durata)
            elif not finale and not segmenti and durata > 3:
                self.punto[chi] += durata - 1.5  # solo silenzio: non lo rileggo ogni volta

    def live(self) -> list[dict]:
        """Battute trascritte finora, per la vista in diretta."""
        if not getattr(self, "battute", None):
            return []
        nomi = {0: t("me"), 1: t("client")}
        return [{"nome": nomi[chi], "ora": f"{int(sec // 60):02d}:{int(sec % 60):02d}", "testo": testo}
                for sec, chi, testo in sorted(self.battute)]

    def _leggi_sistema(self, proc, buf):
        resto = b""
        primo = True
        while chunk := proc.stdout.read(6400):
            if primo:  # la cattura di sistema parte in ritardo: silenzio iniziale per allinearla al microfono
                ritardo = time.monotonic() - self.t0 - len(chunk) / 4 / RATE
                buf.append(np.zeros((max(0, int(ritardo * RATE)), 1), dtype=np.float32))
                primo = False
            dati = resto + chunk
            n = len(dati) // 4 * 4
            resto = dati[n:]
            buf.append(np.frombuffer(dati[:n], dtype=np.float32).reshape(-1, 1))
        if proc.wait() not in (0, -15):
            errore = proc.stderr.read().decode(errors="ignore").strip()
            self.on_stato(t("system_unavailable", err=errore[:80]))

    def ferma(self, on_fatto):
        """Ferma e trascrive in background. on_fatto(modo, testo, id)."""
        for s in self.stream:
            s.stop()
            s.close()
        if self.processo:
            self.processo.terminate()
            self.processo.wait(timeout=5)
            self._lettore.join(timeout=5)  # aspetto gli ultimi pezzi di audio del cliente prima di chiudere
        self.stream = None
        threading.Thread(target=self._sicuro, args=(self._elabora, self.modo, on_fatto), daemon=True).start()

    @staticmethod
    def _segmenti_parlato(audio, rate=RATE):
        """Trova dove c'e' voce (in secondi) con una semplice soglia di energia."""
        finestra = int(rate * 0.03)
        n = len(audio) // finestra
        if n == 0:
            return []
        energia = np.sqrt((audio[: n * finestra].reshape(n, finestra) ** 2).mean(axis=1))
        # Soglia sopra il rumore di fondo (microfoni rumorosi) e relativa alla voce piu' forte
        fondo = np.percentile(energia, 20)
        soglia = max(0.01, 3 * fondo, 0.15 * np.percentile(energia, 95))
        voce = energia > soglia
        segmenti, inizio, silenzio = [], None, 0
        for i, v in enumerate(voce):
            if v:
                inizio = i if inizio is None else inizio
                silenzio = 0
            elif inizio is not None:
                silenzio += 1
                if silenzio * 0.03 > 0.9:  # pausa > 0,9 s: fine della frase
                    segmenti.append((inizio, i - silenzio + 1))
                    inizio, silenzio = None, 0
        if inizio is not None:
            segmenti.append((inizio, n))
        risultato = []
        for a, b in segmenti:
            if (b - a) * 0.03 < 0.4:  # rumori brevi
                continue
            a_s, b_s = max(0, a * 0.03 - 0.2), b * 0.03 + 0.3
            while b_s - a_s > 30:  # pezzi lunghi: blocchi da 30 s
                risultato.append((a_s, a_s + 30))
                a_s += 30
            risultato.append((a_s, b_s))
        return risultato

    def _sicuro(self, funzione, *args):
        """Esegue in background senza mai bloccare l'app in silenzio: l'errore va nella finestra e nel log."""
        try:
            funzione(*args)
        except Exception as e:
            registra_errore(e)
            self.on_stato(t("error", err=f"{type(e).__name__}: {e}"[:120]))

    def _elabora(self, modo, on_fatto):
        """A registrazione ferma: trascrive solo cio' che manca (l'ultima frase) e salva."""
        if self._live.is_alive():
            self._live.join()  # se stava trascrivendo una frase, la finisce; poi trascrivo tutto il resto
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self._aggiorna_tracce()
        if not any(tr.n for tr in self.tracce):
            self.on_stato(t("ready"))
            return
        resto = max(tr.n / RATE - p for tr, p in zip(self.tracce, self.punto))
        self.on_stato(t("transcribing", sec=f"{max(resto, 0):.0f}"))
        self._passo_live(finale=True)

        if modo == "dettatura":
            testo = " ".join(te for _, _, te in sorted(self.battute))
            id_ = archivio.crea("dettatura", testo)
        else:
            testo = self._testo_call()
            id_ = f"call_{stamp}"
            if SALVA_AUDIO_CALL:
                lung = max(tr.n for tr in self.tracce)
                misto = np.zeros(lung, dtype=np.float32)
                for tr in self.tracce:
                    misto[: tr.n] += tr.audio() / max(tr.picco, 1e-3)
                sf.write(archivio.CARTELLA / f"{id_}.wav", misto / max(np.abs(misto).max(), 1e-9) * 0.9, RATE)
            archivio.salva(id_, titolo("call", stamp), testo)
        self.on_stato(t("ready"))
        on_fatto(modo, testo, id_)

    def _testo_call(self):
        """Battute in ordine di tempo con l'etichetta di chi parla."""
        nomi = {0: t("me"), 1: t("client")}
        righe, ultimo = [], None
        for sec, chi, testo in sorted(self.battute):
            if chi == ultimo:  # stessa persona che continua: unisco
                righe[-1] += " " + testo
            else:
                righe.append(f"**{nomi[chi]}** [{int(sec // 60):02d}:{int(sec % 60):02d}]: {testo}")
            ultimo = chi
        # Avviso se dal lato Cliente non e' arrivato nulla (permesso mancante o nessun audio dal Mac)
        if len(self.tracce) < 2 or self.tracce[1].picco < 0.001:
            righe.append(t("no_client_audio", client=t("client")))
        return "\n\n".join(righe)
