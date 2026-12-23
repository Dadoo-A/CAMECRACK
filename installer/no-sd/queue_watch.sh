#!/bin/sh
# Reboots the camera when its video frame queue stays stuck full: the picture is then ~3 s
# late instead of ~0.5 s, and only a restart was seen to clear it. While stuck, the camera
# app logs "limitation of frame depth" several times per second.
# At most one reboot per hour (uptime check). Disable: touch $CC/queue_watch_off
CC=/etc/config/camecrack
: "${MSG:=/var/log/messages}" "${UPTIME:=/proc/uptime}" "${REBOOT:=reboot}"
: "${PERIOD:=60}" "${LOG:=$CC/boot.log}"
stuck=0; last=""
while sleep "$PERIOD"; do
  if [ -f "$CC/queue_watch_off" ] || [ -f /tmp/camecrack_ap ]; then stuck=0; continue; fi
  # .0 = previous log file, needed just after a rotation
  recent=$(cat "$MSG.0" "$MSG" 2>/dev/null | tail -n 100 | grep "limitation of frame depth")
  n=$(echo "$recent" | grep -c depth); new=$(echo "$recent" | tail -n 1)
  # the newest message must differ from the last check: old lines do not count
  if [ "$n" -ge 20 ] && [ "$new" != "$last" ]; then stuck=$((stuck+1)); else stuck=0; fi
  last=$new
  [ "$stuck" -ge 5 ] || continue
  up=$(cut -d. -f1 "$UPTIME")
  [ "$up" -ge 3600 ] || continue
  echo "[$(date +%H:%M:%S)] queue_watch: frame queue stuck, reboot (uptime ${up}s)" >> "$LOG"
  sync; $REBOOT; exit 0
done
