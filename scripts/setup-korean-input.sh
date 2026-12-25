#!/bin/bash
# Fcitx5 + Hangul for KDE Plasma 6 on Wayland. Existing files are backed up. Right Alt = Hangul key.
set -euo pipefail
[ "${XDG_CURRENT_DESKTOP:-}" = KDE ] && [ "${XDG_SESSION_TYPE:-}" = wayland ] || { echo "KDE Plasma (Wayland) 세션에서 실행하세요" >&2; exit 1; }
PK=(fcitx5 fcitx5-qt fcitx5-gtk fcitx5-configtool fcitx5-hangul noto-fonts-cjk)
pacman -Q "${PK[@]}" >/dev/null 2>&1 || pkexec pacman -S --needed --noconfirm "${PK[@]}"
C=${XDG_CONFIG_HOME:-$HOME/.config}; mkdir -p "$C/fcitx5" "$C/environment.d"; P="$C/fcitx5/profile"
if ! grep -qx 'Name=hangul' "$P" 2>/dev/null; then
  pkill -x fcitx5 && sleep 1 || true      # it rewrites the profile on exit
  [ -e "$P" ] && cp "$P" "$P.bak-$(date +%s)"
  printf '[Groups/0]\nName=Default\nDefault Layout=us\nDefaultIM=hangul\n\n[Groups/0/Items/0]\nName=keyboard-us\nLayout=\n\n[Groups/0/Items/1]\nName=hangul\nLayout=\n\n[GroupOrder]\n0=Default\n' > "$P"
fi
echo 'XMODIFIERS=@im=fcitx' > "$C/environment.d/im.conf"
D=/usr/share/applications/org.fcitx.Fcitx5.desktop
if [ "$(kreadconfig6 --file kwinrc --group Wayland --key InputMethod)" != "$D" ] || ! pgrep -x fcitx5 >/dev/null; then
  # --notify matters: without it KWin does not start the input method until the next login
  kwriteconfig6 --notify --file kwinrc --group Wayland --key InputMethod --delete || true
  kwriteconfig6 --notify --file kwinrc --group Wayland --key InputMethod "$D"
  busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure
fi
K=(kwriteconfig6 --notify --file kxkbrc --group Layout --key)
O=$(kreadconfig6 --file kxkbrc --group Layout --key Options)
if [[ ",$O," != *,korean:ralt_hangul,* ]]; then
  "${K[@]}" ResetOldOptions --type bool true; "${K[@]}" Use --type bool true
  [ -n "$(kreadconfig6 --file kxkbrc --group Layout --key LayoutList)" ] || "${K[@]}" LayoutList us
  "${K[@]}" Options "${O:+$O,}korean:ralt_hangul"
fi
echo "완료: 오른쪽 Alt 또는 Ctrl+Space 로 한/영 전환. X11 앱은 다시 로그인한 뒤 적용됩니다."
