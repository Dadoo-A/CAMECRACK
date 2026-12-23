#!/bin/sh
# Reboots the camera when its video frame queue stays stuck full: the picture is then ~3 s
# late instead of ~0.5 s, and only a restart was seen to clear it. While stuck, the camera
# app logs "limitation of frame depth" several times per second.
# Known trigger (2026-12-23): on a night -> day switch the encoder loses its 15 fps limit and
# runs at ~23 fps, too much for the CPU. It does not recover: after such a switch, wait
# FAST checks (~1 min) instead of SLOW ones (5 min).
# At most one reboot per hour (uptime check). Disable: touch $CC/queue_watch_off
CC=/etc/config/camecrack
: "${MSG:=/var/log/messages}" "${UPTIME:=/proc/uptime}" "${REBOOT:=reboot}"
: "${PERIOD:=30}" "${SLOW:=10}" "${FAST:=2}" "${LOG:=$CC/boot.log}"
stuck=0; last=""; need=$SLOW
while sleep "$PERIOD"; do
  if [ -f "$CC/queue_watch_off" ] || [ -f /tmp/camecrack_ap ]; then stuck=0; continue; fi
  # remembered until the reboot: the line leaves the log after a few minutes
  if [ "$need" = "$SLOW" ] && cat "$MSG.0" "$MSG" 2>/dev/null | grep -q "switching isp mode -> day"; then need=$FAST; fi
  # .0 = previous log file, needed just after a rotation
  recent=$(cat "$MSG.0" "$MSG" 2>/dev/null | tail -n 100 | grep "limitation of frame depth")
  n=$(echo "$recent" | grep -c depth); new=$(echo "$recent" | tail -n 1)
  # the newest message must differ from the last check: old lines do not count
  if [ "$n" -ge 20 ] && [ "$new" != "$last" ]; then stuck=$((stuck+1)); else stuck=0; fi
  last=$new
  [ "$stuck" -ge "$need" ] || continue
  up=$(cut -d. -f1 "$UPTIME")
  [ "$up" -ge 3600 ] || continue
  echo "[$(date +%H:%M:%S)] queue_watch: frame queue stuck, reboot (uptime ${up}s, after $stuck checks)" >> "$LOG"
  sync; $REBOOT; exit 0
done
