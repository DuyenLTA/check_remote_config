#!/usr/bin/env bash
# Phien Claude Code publish report thanh artifact cho lenh /publish-report tren Discord (02/12/2026).
# Chay tren may bot chinh (Ubuntu), SAU deploy/cai-24-24-ubuntu.sh:
#   bash deploy/cai-phien-publish-ubuntu.sh       (chay lai nhieu lan khong sao)
# Lam:
#   1. cai tmux neu thieu
#   2. systemd user service `rcr-publish`: mo tmux session `rcr-publish` chay Claude Code tuong tac trong thu muc
#      repo, NGOI CHO (khong /loop - khong ton token khi khong ai goi). QA go /publish-report tren Discord thi bot go
#      `/clear` + `/publish-report hang-cho` vao phien nay. Phien chet thi tu mo lai.
#   3. go timer mo lai phien moi 6 ngay cua ban /loop cu (khong can nua)
#   4. in cach lam LAN DAU (bat buoc co nguoi): attach tmux, xac nhan tin cay thu muc / dang nhap
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
UNIT="$HOME/.config/systemd/user/rcr-publish.service"
CLAUDE_BIN="$(command -v claude || true)"
ok()   { echo "  [OK] $*"; }

[ "$(uname -s)" = "Linux" ] || { echo "Script nay chi chay tren Ubuntu/Linux." >&2; exit 1; }
[ -n "$CLAUDE_BIN" ] || { echo "Khong thay lenh claude trong PATH - cai Claude Code truoc." >&2; exit 1; }
[ -x "$REPO/.venv/bin/rcr-publish" ] || { echo "Chua co $REPO/.venv/bin/rcr-publish - chay: $REPO/.venv/bin/pip install -e $REPO" >&2; exit 1; }

echo "1. tmux"
command -v tmux >/dev/null 2>&1 || sudo apt-get install -y -qq tmux >/dev/null
ok "$(tmux -V)"

echo "2. Service rcr-publish"
mkdir -p "$(dirname "$UNIT")"
# Chi mo dung tool can dung: Artifact (publish) + Read (doc ban sao bo anh) + Bash rcr-publish / sed (tao ban sao).
cat > "$UNIT" <<EOF
[Unit]
Description=Claude Code publish report rcr-bot thanh artifact (cho lenh /publish-report Discord)
After=network-online.target
StartLimitIntervalSec=0

[Service]
Type=forking
WorkingDirectory=$REPO
Environment=PATH=$(dirname "$CLAUDE_BIN"):$REPO/.venv/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/tmux new-session -d -s rcr-publish -c $REPO "$CLAUDE_BIN --allowedTools Artifact Read 'Bash($REPO/.venv/bin/rcr-publish:*)' 'Bash(sed:*)'"
ExecStop=/usr/bin/tmux kill-session -t rcr-publish
Restart=always
RestartSec=60

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable rcr-publish >/dev/null 2>&1
systemctl --user restart rcr-publish
ok "service rcr-publish: $(systemctl --user is-active rcr-publish)"

echo "3. Go timer mo lai phien cua ban /loop cu"
systemctl --user disable --now rcr-publish-restart.timer >/dev/null 2>&1 || true
rm -f "$(dirname "$UNIT")/rcr-publish-restart.timer" "$(dirname "$UNIT")/rcr-publish-restart.service"
systemctl --user daemon-reload
ok "da go (neu co)"

cat <<EOF

4. LAN DAU - can nguoi ngoi may (chi mot lan):
   tmux attach -t rcr-publish
   - Claude Code hoi tin cay thu muc $REPO -> chon Yes. Chua dang nhap thi dang nhap.
   - Thay o nhap lenh trong la xong (phien ngoi cho, bot go lenh khi QA goi /publish-report).
   - Thoat ra ma KHONG tat phien: bam Ctrl+B roi D.
   Kiem lai bat cu luc nao: tmux attach -t rcr-publish  |  systemctl --user status rcr-publish
EOF
