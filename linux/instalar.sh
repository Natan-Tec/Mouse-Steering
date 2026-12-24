#!/bin/bash
# Instala o Mouse Volante (Mint/Ubuntu/Debian). Rode SEM sudo: bash instalar.sh
set -e
if [ "$EUID" -eq 0 ]; then
    echo "Rode sem sudo: bash instalar.sh"
    exit 1
fi
ORIGEM="$(dirname "$(readlink -f "$0")")"
DESTINO="$HOME/.local/share/mouse-volante"

sudo apt update || true
sudo apt install -y python3-evdev python3-tk

# permissões para ler mouse/teclado e criar o controle virtual
sudo usermod -aG input "$USER"
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' |
    sudo tee /etc/udev/rules.d/99-mouse-volante.rules >/dev/null
echo uinput | sudo tee /etc/modules-load.d/mouse-volante.conf >/dev/null
sudo modprobe uinput
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=uinput

# programa e atalho no menu (sem terminal)
mkdir -p "$DESTINO" "$HOME/.local/share/applications"
cp "$ORIGEM/mouse_volante_linux.py" "$DESTINO/"
cat > "$HOME/.local/share/applications/mouse-volante.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=Mouse Volante
Comment=Mouse como controle Xbox 360
Exec=python3 "$DESTINO/mouse_volante_linux.py"
Icon=input-gaming
Terminal=false
Categories=Game;
FIM

echo
echo "Pronto. Reinicie o PC e abra 'Mouse Volante' no menu."
