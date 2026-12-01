// Cattura l'audio in arrivo (Meet, Zoom, Teams, chiamate iPhone inoltrate sul Mac...) senza BlackHole.
// Metodo principale: "tap" audio di Core Audio su tutto quello che il Mac riproduce (macOS 14.2+),
// che prende anche le chiamate di FaceTime/iPhone. Riserva: ScreenCaptureKit.
// Scrive su stdout campioni float32 mono a 16 kHz finche' non riceve SIGTERM.
// Compilazione: swiftc -O audio_sistema.swift -o audio_sistema

import AVFoundation
import CoreAudio
import Foundation
import ScreenCaptureKit

let out = FileHandle.standardOutput
let formatoUscita = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 16000, channels: 1, interleaved: true)!

func log(_ s: String) { FileHandle.standardError.write((s + "\n").data(using: .utf8)!) }

func scrivi(_ buffer: AVAudioPCMBuffer) {
    guard let dati = buffer.floatChannelData?[0], buffer.frameLength > 0 else { return }
    out.write(Data(bytes: dati, count: Int(buffer.frameLength) * MemoryLayout<Float>.size))
}

/// Converte qualsiasi formato in mono 16 kHz.
final class Convertitore {
    private var converter: AVAudioConverter?
    private var formatoIngresso: AVAudioFormat?

    func converti(_ ingresso: AVAudioPCMBuffer) {
        if formatoIngresso != ingresso.format {
            formatoIngresso = ingresso.format
            converter = AVAudioConverter(from: ingresso.format, to: formatoUscita)
        }
        guard let converter else { return }
        let capienza = AVAudioFrameCount(Double(ingresso.frameLength) * 16000 / ingresso.format.sampleRate) + 32
        guard let uscita = AVAudioPCMBuffer(pcmFormat: formatoUscita, frameCapacity: capienza) else { return }
        var fornito = false
        var errore: NSError?
        converter.convert(to: uscita, error: &errore) { _, stato in
            if fornito { stato.pointee = .noDataNow; return nil }
            fornito = true
            stato.pointee = .haveData
            return ingresso
        }
        scrivi(uscita)
    }
}

// MARK: - Metodo principale: tap di Core Audio

func proprieta<T>(_ oggetto: AudioObjectID, _ selettore: AudioObjectPropertySelector, _ valore: inout T) -> OSStatus {
    var indirizzo = AudioObjectPropertyAddress(mSelector: selettore, mScope: kAudioObjectPropertyScopeGlobal,
                                               mElement: kAudioObjectPropertyElementMain)
    var dimensione = UInt32(MemoryLayout<T>.size)
    return AudioObjectGetPropertyData(oggetto, &indirizzo, 0, nil, &dimensione, &valore)
}

final class TapAudio {
    private var tap = AudioObjectID(kAudioObjectUnknown)
    private var aggregato = AudioObjectID(kAudioObjectUnknown)
    private var proc: AudioDeviceIOProcID?
    private let convertitore = Convertitore()

    func avvia() throws {
        guard #available(macOS 14.2, *) else { throw NSError(domain: "tap", code: 1) }
        let descrizione = CATapDescription(stereoGlobalTapButExcludeProcesses: [])
        descrizione.isPrivate = true
        descrizione.muteBehavior = .unmuted
        var st = AudioHardwareCreateProcessTap(descrizione, &tap)
        guard st == noErr else { throw NSError(domain: "tap-create", code: Int(st)) }

        var formatoTap = AudioStreamBasicDescription()
        st = proprieta(tap, kAudioTapPropertyFormat, &formatoTap)
        guard st == noErr, let formato = AVAudioFormat(streamDescription: &formatoTap) else {
            throw NSError(domain: "tap-format", code: Int(st))
        }

        var uscita = AudioObjectID(kAudioObjectUnknown)
        st = proprieta(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyDefaultSystemOutputDevice, &uscita)
        guard st == noErr else { throw NSError(domain: "tap-output", code: Int(st)) }
        var uidUscita: CFString = "" as CFString
        st = proprieta(uscita, kAudioDevicePropertyDeviceUID, &uidUscita)
        guard st == noErr else { throw NSError(domain: "tap-uid", code: Int(st)) }

        let config: [String: Any] = [
            kAudioAggregateDeviceNameKey: "Trascrittore",
            kAudioAggregateDeviceUIDKey: UUID().uuidString,
            kAudioAggregateDeviceMainSubDeviceKey: uidUscita as String,
            kAudioAggregateDeviceIsPrivateKey: true,
            kAudioAggregateDeviceIsStackedKey: false,
            kAudioAggregateDeviceTapAutoStartKey: true,
            kAudioAggregateDeviceSubDeviceListKey: [[kAudioSubDeviceUIDKey: uidUscita as String]],
            kAudioAggregateDeviceTapListKey: [[kAudioSubTapDriftCompensationKey: true,
                                               kAudioSubTapUIDKey: descrizione.uuid.uuidString]],
        ]
        st = AudioHardwareCreateAggregateDevice(config as CFDictionary, &aggregato)
        guard st == noErr else { throw NSError(domain: "tap-aggregate", code: Int(st)) }

        st = AudioDeviceCreateIOProcIDWithBlock(&proc, aggregato, DispatchQueue(label: "tap")) {
            [convertitore] _, ingresso, _, _, _ in
            guard let buffer = AVAudioPCMBuffer(pcmFormat: formato, bufferListNoCopy: ingresso, deallocator: nil)
            else { return }
            convertitore.converti(buffer)
        }
        guard st == noErr, let proc else { throw NSError(domain: "tap-ioproc", code: Int(st)) }
        st = AudioDeviceStart(aggregato, proc)
        guard st == noErr else { throw NSError(domain: "tap-start", code: Int(st)) }
    }

    func ferma() {
        if let proc { AudioDeviceStop(aggregato, proc); AudioDeviceDestroyIOProcID(aggregato, proc) }
        if aggregato != kAudioObjectUnknown { AudioHardwareDestroyAggregateDevice(aggregato) }
        if #available(macOS 14.2, *), tap != kAudioObjectUnknown { AudioHardwareDestroyProcessTap(tap) }
    }
}

// MARK: - Riserva: ScreenCaptureKit

final class CatturaSchermo: NSObject, SCStreamOutput, SCStreamDelegate {
    private var stream: SCStream?

    func avvia() async throws {
        let contenuto = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
        guard let display = contenuto.displays.first else { throw NSError(domain: "audio", code: 1) }
        let cfg = SCStreamConfiguration()
        cfg.capturesAudio = true
        cfg.excludesCurrentProcessAudio = true
        cfg.sampleRate = 16000
        cfg.channelCount = 1
        cfg.width = 2
        cfg.height = 2
        cfg.minimumFrameInterval = CMTime(value: 1, timescale: 1)
        let s = SCStream(filter: SCContentFilter(display: display, excludingWindows: []), configuration: cfg, delegate: self)
        try s.addStreamOutput(self, type: .audio, sampleHandlerQueue: DispatchQueue(label: "audio"))
        try await s.startCapture()
        stream = s
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .audio, let blocco = sb.dataBuffer else { return }
        var lunghezza = 0
        var puntatore: UnsafeMutablePointer<CChar>?
        guard CMBlockBufferGetDataPointer(blocco, atOffset: 0, lengthAtOffsetOut: nil,
                                          totalLengthOut: &lunghezza, dataPointerOut: &puntatore) == noErr,
              let p = puntatore else { return }
        out.write(Data(bytes: p, count: lunghezza))
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        log("Cattura interrotta: \(error.localizedDescription)")
        exit(1)
    }
}

let tapAudio = TapAudio()
let catturaSchermo = CatturaSchermo()
signal(SIGPIPE) { _ in exit(0) }
let segnale = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
signal(SIGTERM, SIG_IGN)
segnale.setEventHandler { tapAudio.ferma(); exit(0) }
segnale.resume()

let forzaSchermo = CommandLine.arguments.contains("--schermo")
do {
    if forzaSchermo { throw NSError(domain: "schermo", code: 0) }
    try tapAudio.avvia()
    log("OK tap")
} catch {
    if !forzaSchermo { log("Tap non disponibile (\(error)), uso ScreenCaptureKit") }
    tapAudio.ferma()
    Task {
        do {
            try await catturaSchermo.avvia()
            log("OK schermo")
        } catch {
            log("ERRORE: \(error.localizedDescription)")
            exit(2)
        }
    }
}
RunLoop.main.run()
