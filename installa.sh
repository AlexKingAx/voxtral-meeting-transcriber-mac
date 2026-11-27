#!/bin/zsh
# Installa Trascrittore: ambiente Python, Trascrittore.app in ~/Applications e server MCP in Claude Code.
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

echo "→ Icona"
.venv/bin/python icona/crea_icona.py >/dev/null

echo "→ Trascrittore.app"
APP="$HOME/Applications/Trascrittore.app"
PYBASE="$(.venv/bin/python -c 'import sys; print(sys.base_prefix)')"
SITE="$(.venv/bin/python -c 'import site; print(site.getsitepackages()[0])')"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
# Copia dell'interprete dentro l'app: cosi' Dock, Spotlight e permessi macOS vedono "Trascrittore", non "Python"
cp "$PYBASE/Resources/Python.app/Contents/MacOS/Python" "$APP/Contents/MacOS/Trascrittore"
cp icona/Trascrittore.icns "$APP/Contents/Resources/Trascrittore.icns"

cat > "$APP/Contents/MacOS/avvia" <<FINE
#!/bin/zsh
cd "$DIR"
export PYTHONPATH="$DIR:$SITE"
exec "\${0:A:h}/Trascrittore" "$DIR/app.py"
FINE
chmod +x "$APP/Contents/MacOS/avvia"

cat > "$APP/Contents/Info.plist" <<'FINE'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Trascrittore</string>
  <key>CFBundleDisplayName</key><string>Trascrittore</string>
  <key>CFBundleIdentifier</key><string>local.trascrittore.voxtral</string>
  <key>CFBundleExecutable</key><string>avvia</string>
  <key>CFBundleIconFile</key><string>Trascrittore</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.productivity</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSMicrophoneUsageDescription</key><string>Trascrittore registra la tua voce per dettature e call.</string>
  <key>NSAudioCaptureUsageDescription</key><string>Trascrittore registra l'audio in arrivo durante le call.</string>
  <key>NSScreenCaptureUsageDescription</key><string>Trascrittore cattura solo l'audio di sistema delle call, non lo schermo.</string>
</dict></plist>
FINE

codesign --force --deep -s - "$APP" 2>/dev/null
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP"
mdimport "$APP" 2>/dev/null || true

if command -v claude >/dev/null; then
  echo "→ Server MCP per Claude Code"
  claude mcp remove trascrizioni -s user >/dev/null 2>&1 || true
  claude mcp remove trascrittore -s user >/dev/null 2>&1 || true
  claude mcp add trascrittore -s user -- "$DIR/.venv/bin/python" "$DIR/mcp_server.py"
fi

echo "✓ Fatto. Cerca \"Trascrittore\" con Spotlight (⌘ Spazio) o aprila da ~/Applications."
