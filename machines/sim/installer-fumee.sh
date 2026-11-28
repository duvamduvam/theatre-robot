#!/bin/bash
# Installe (ou retire, avec --desinstaller) la minuterie systemd UTILISATEUR de la fumée
# nocturne (lot F). Sans sudo : tout vit dans ~/.config/systemd/user/.
#   ./installer-fumee.sh                 copie les unités, active la minuterie
#   ./installer-fumee.sh --desinstaller  arrête, désactive et supprime les unités
# F2 (28/11) : l'unité lance le programme F1 (`python3 -u -m fumee --minuterie`) depuis le
# machines/sim de ce checkout, plus fumee.sh. Relancer l'installeur depuis le checkout de main une
# fois le lot fusionné (un worktree peut disparaître) : c'est le CODE du programme qui en vient ; la
# révision fumée, elle, est toujours origin/main, dans l'arbre de la fumée.
# Ne modifie rien d'autre ; l'état et le journal restent dans ~/.local/state/didier-fumee/.
set -euo pipefail

ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# L1e-4c (11/11) : le programme (fumee/) et ce script vivent côte à côte dans machines/sim/.
SIM="$ICI"
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

if [ "${1:-}" = "--desinstaller" ]; then
  systemctl --user disable --now didier-fumee.timer 2>/dev/null || true
  rm -f "$DEST/didier-fumee.service" "$DEST/didier-fumee.timer"
  systemctl --user daemon-reload
  echo "minuterie didier-fumee désinstallée (journal conservé dans ~/.local/state/didier-fumee/)"
  exit 0
fi
[ -f "$SIM/fumee/__main__.py" ] || { echo "programme de fumée introuvable : $SIM/fumee/__main__.py" >&2; exit 2; }

mkdir -p "$DEST"
sed "s|@SIM@|$SIM|g" "$ICI/didier-fumee.service" >"$DEST/didier-fumee.service"
cp "$ICI/didier-fumee.timer" "$DEST/didier-fumee.timer"
systemctl --user daemon-reload
systemctl --user enable --now didier-fumee.timer
echo "installé : python3 -u -m fumee --minuterie dans $SIM, toutes les 30 min"
systemctl --user list-timers didier-fumee.timer --no-pager
