#!/data/data/com.termux/files/usr/bin/sh
set -eu

: "${SVDIR:?Open a Termux login shell with termux-services installed}"
test -x "$SVDIR/tailscaled/run" || { echo "Install the tailscaled service first" >&2; exit 1; }
python3 -c 'import os, time; os.close(os.timerfd_create(time.CLOCK_BOOTTIME))' ||
  { echo "Install Termux Python 3.13 or later with timerfd support" >&2; exit 1; }
command -v curl >/dev/null
service="$SVDIR/tailscale-watchdog"
mkdir -p "$service/log"
ln -sf "$PREFIX/share/termux-services/svlogger" "$service/log/run"
install -m 700 "$(dirname "$0")/watchdog.py" "$service/run.new"
mv "$service/run.new" "$service/run"
# Allow runsvdir to discover the new service before asking runit to start it.
for i in 1 2 3 4 5 6 7 8 9 10; do
  [ -p "$service/supervise/ok" ] && break
  sleep 1
done
sv-enable tailscale-watchdog
sv restart tailscale-watchdog
sv status tailscale-watchdog
