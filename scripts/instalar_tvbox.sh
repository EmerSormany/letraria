#!/bin/sh
# Instala o Letraria na TV Box Armbian e cria o ícone na área de trabalho.
# Rode DEPOIS de corrigir o CRLF do Windows:
#   sed -i 's/\r$//' scripts/instalar_tvbox.sh && sh scripts/instalar_tvbox.sh

set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "==> Corrigindo quebra de linha Windows (CRLF) nos scripts"
find "$ROOT" -type f \( -name '*.sh' -o -name '*.desktop' \) -print0 \
  | xargs -0 sed -i 's/\r$//'

chmod +x "$ROOT/scripts/run_tvbox.sh" "$ROOT/scripts/instalar_tvbox.sh" "$ROOT/scripts/consertar_atalho.sh" "$ROOT/run.sh" 2>/dev/null || true

echo "==> Pacotes do sistema (precisa da senha do sudo)"
sudo apt update
sudo apt install -y \
  python3 python3-pip python3-venv \
  python3-pygame python3-numpy \
  libsdl2-2.0-0 libsdl2-mixer-2.0-0 libsdl2-image-2.0-0 \
  fonts-dejavu-core

if ! python3 -c "import pygame, numpy" >/dev/null 2>&1; then
  echo "==> pygame da distro falhou; tentando pip --user"
  python3 -m pip install --user pygame numpy || true
fi

python3 -c "import pygame, numpy; print('pygame', pygame.version.ver)"

ICON="$ROOT/assets/art/letraria_icon.png"
if [ ! -f "$ICON" ]; then
  ICON="$ROOT/assets/art/letraria_icon.jpg"
fi
if [ ! -f "$ICON" ]; then
  echo "Aviso: ícone não encontrado em assets/art/"
  ICON=
fi

if [ -d "$HOME/Área de trabalho" ]; then
  DESKTOP="$HOME/Área de trabalho"
elif [ -d "$HOME/Desktop" ]; then
  DESKTOP="$HOME/Desktop"
else
  DESKTOP="$HOME/Área de trabalho"
  mkdir -p "$DESKTOP"
fi

mkdir -p "$HOME/.local/share/applications"
mkdir -p "$HOME/.local/share/icons/hicolor/256x256/apps"
if [ -n "$ICON" ]; then
  cp "$ICON" "$HOME/.local/share/icons/hicolor/256x256/apps/letraria.png"
fi

DESKTOP_FILE="$DESKTOP/Letraria.desktop"
MENU_FILE="$HOME/.local/share/applications/letraria.desktop"

cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Letraria
Comment=Vale das Descobertas — jogue com as letras
Exec=/bin/sh $ROOT/scripts/run_tvbox.sh
Path=$ROOT
Icon=${ICON:-letraria}
Terminal=false
StartupNotify=true
Categories=Education;Game;
EOF

sed -i 's/\r$//' "$DESKTOP_FILE"
cp "$DESKTOP_FILE" "$MENU_FILE"
chmod +x "$DESKTOP_FILE" "$MENU_FILE" "$ROOT/scripts/run_tvbox.sh"

if command -v gio >/dev/null 2>&1; then
  gio set "$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true
  gio set "$DESKTOP_FILE" metadata::xfce-exe-checksum "$(sha256sum "$DESKTOP_FILE" | awk '{print $1}')" 2>/dev/null || true
fi

echo
echo "Pronto."
echo "Jogo:     $ROOT"
echo "Atalho:   $DESKTOP_FILE"
echo "Para testar agora:  $ROOT/scripts/run_tvbox.sh"
echo "Ou dê dois cliques no ícone Letraria na área de trabalho."
