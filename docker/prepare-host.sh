#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077

if [ "$(id -u)" -eq 0 ]; then
    echo 'Bu betiği sudo olmadan, masaüstü kullanıcınızla çalıştırın.' >&2
    exit 1
fi

if [ ! -e .env ]; then
    cat > .env <<EOF
LOCAL_UID=$(id -u)
LOCAL_GID=$(id -g)
ROS_DOMAIN_ID=42
ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
GZ_PARTITION=drone-$(id -u)-$(hostname -s)
LIBGL_ALWAYS_SOFTWARE=1
EOF
    echo '.env oluşturuldu; mevcut dosyalar sonraki çalıştırmalarda korunur.'
else
    echo 'Mevcut .env korundu; LOCAL_UID / LOCAL_GID değerlerini kontrol edin.'
fi

mkdir -p ros2_ws/src runtime/sitl
if [ -z "${DISPLAY:-}" ]; then
    touch .docker.xauth
    chmod 600 .docker.xauth
    echo 'DISPLAY boş: yalnızca ekransız kullanım hazırlandı.'
    exit 0
fi

command -v xauth >/dev/null || {
    echo 'xauth bulunamadı. README içindeki ana makine bağımlılıklarına bakın.' >&2
    exit 1
}
cookie=$(xauth nlist "$DISPLAY")
if [ -z "$cookie" ]; then
    echo 'Bu DISPLAY için X11 çerezi bulunamadı. Masaüstü terminalinden tekrar deneyin.' >&2
    exit 1
fi
auth_tmp=$(mktemp .docker.xauth.XXXXXX)
trap 'rm -f -- "$auth_tmp"' EXIT
# FamilyWild permits the container hostname to differ from the desktop hostname.
printf '%s\n' "$cookie" | sed 's/^..../ffff/' | xauth -f "$auth_tmp" nmerge -
# Preserve the inode so an existing bind mount sees the renewed cookie.
cat "$auth_tmp" > .docker.xauth
chmod 600 .docker.xauth
echo 'X11 / XWayland erişim çerezi hazırlandı; xhost ayarları değiştirilmedi.'
