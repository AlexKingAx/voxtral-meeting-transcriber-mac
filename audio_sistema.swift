// Cattura l'audio di sistema (Meet, Zoom, Teams...) con ScreenCaptureKit, senza BlackHole.
// Scrive su stdout campioni float32 mono a 16 kHz finche' non riceve SIGTERM.
// Compilazione: swiftc -O audio_sistema.swift -o audio_sistema

import AVFoundation
import Foundation
import ScreenCaptureKit

final class Catturatore: NSObject, SCStreamOutput, SCStreamDelegate {
    private var stream: SCStream?
    private let out = FileHandle.standardOutput

    func avvia() async throws {
        let contenuto = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
        guard let display = contenuto.displays.first else { throw NSError(domain: "audio", code: 1) }
        let filtro = SCContentFilter(display: display, excludingWindows: [])
        let cfg = SCStreamConfiguration()
        cfg.capturesAudio = true
        cfg.excludesCurrentProcessAudio = true
        cfg.sampleRate = 16000
        cfg.channelCount = 1
        // Il video non ci serve: lo riduciamo al minimo per non sprecare risorse
        cfg.width = 2
        cfg.height = 2
        cfg.minimumFrameInterval = CMTime(value: 1, timescale: 1)
        let s = SCStream(filter: filtro, configuration: cfg, delegate: self)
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
        FileHandle.standardError.write("Cattura interrotta: \(error.localizedDescription)\n".data(using: .utf8)!)
        exit(1)
    }
}

let catturatore = Catturatore()
signal(SIGTERM) { _ in exit(0) }
signal(SIGPIPE) { _ in exit(0) }
Task {
    do {
        try await catturatore.avvia()
        FileHandle.standardError.write("OK\n".data(using: .utf8)!)
    } catch {
        FileHandle.standardError.write("ERRORE: \(error.localizedDescription)\n".data(using: .utf8)!)
        exit(2)
    }
}
RunLoop.main.run()
