#!/bin/zsh
# Installa il Trascrittore: ambiente Python, Trascrittore.app in ~/Applications e server MCP in Claude Code.
set -e
DIR="${0:A:h}"
cd "$DIR"

command -v uv >/dev/null || { echo "Serve uv: brew install uv"; exit 1; }
command -v ffmpeg >/dev/null || brew install ffmpeg

echo "→ Ambiente Python"
uv venv -q --allow-existing --python 3.12 .venv
uv pip install -q --python .venv/bin/python -r requirements.txt

echo "→ Modulo audio di sistema"
swiftc -O audio_sistema.swift -o audio_sistema

echo "→ Trascrittore.app"
APP="$HOME/Applications/Trascrittore.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/MacOS/Trascrittore" <<EOF
#!/bin/zsh
cd "$DIR"
exec "$DIR/.venv/bin/python" "$DIR/app.py"
EOF
chmod +x "$APP/Contents/MacOS/Trascrittore"
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Trascrittore</string>
  <key>CFBundleIdentifier</key><string>local.trascrittore.voxtral</string>
  <key>CFBundleExecutable</key><string>Trascrittore</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>LSUIElement</key><true/>
  <key>NSAudioCaptureUsageDescription</key><string>Serve per trascrivere l'audio delle videocall.</string>
  <key>NSMicrophoneUsageDescription</key><string>Serve per trascrivere dettature e call in locale.</string>
</dict></plist>
EOF

if command -v claude >/dev/null; then
  echo "→ Server MCP per Claude Code"
  claude mcp remove trascrizioni -s user >/dev/null 2>&1 || true
  claude mcp add trascrizioni -s user -- "$DIR/.venv/bin/python" "$DIR/mcp_server.py"
fi

echo "✓ Fatto. Apri ~/Applications/Trascrittore.app (icona 🎙 nella barra dei menu)."
