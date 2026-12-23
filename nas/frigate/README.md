# Frigate on a NAS

Web UI for both cameras: live view, motion detection, person and cat detection, recordings and
snapshots. Written for [Frigate](https://frigate.video) 0.18 on a Linux Docker host with an Intel
iGPU. Detection runs on the server; the cameras only send video.

## Install

1. Create the folders `<CONFIG_ROOT>/frigate` and `<MEDIA_ROOT>`.
2. Copy `config.example.yml` to `<CONFIG_ROOT>/frigate/config.yml`.
3. Deploy `docker-compose.yml` (Portainer stack or `docker compose up -d`) with these variables:

   | Variable | Meaning |
   |---|---|
   | `CONFIG_ROOT` | folder holding the container configs |
   | `MEDIA_ROOT` | folder for recordings, on a large disk |
   | `HOST_IP` | LAN IP of the Docker host |
   | `LSC_HOST` | IP of the AK3918EV330 camera |
   | `YY_HOST` | IP of the YYOS camera |

4. Read the generated `admin` password: `docker logs frigate 2>&1 | grep -i password`.
5. Publish `http://127.0.0.1:8971` through your reverse proxy, with **WebSockets enabled** and
   HTTPS. Keep it on the LAN or behind a VPN.

Then check **System > Metrics**: the detector should show an inference time, and the GPU some load.

## Good to know

- **Point Home Assistant at Frigate, not at the camera.** The LSC RTSP server handles a single
  client. On the same host, use `rtsp://127.0.0.1:8554/lsc_h264` (or `lsc`, `yy`, `yy_sub`).
  Stop any other go2rtc that reads the LSC camera directly.
- The restream on 8554 has no login, so the compose file only binds it to `127.0.0.1`.
- **LSC frame rate**: about 15 fps by day and 10 at night (the camera slows down in the dark).
- **Both cameras are read over UDP** (`#transport=udp`). On the LSC, TCP freezes the picture when the
  camera's send queue fills up; the YYOS camera works well either way. If no picture arrives through
  Docker, remove that suffix to go back to TCP.
- **LSC is decoded by the CPU**: the Intel decoder garbled part of its frames on Windows. To try the
  iGPU anyway, remove `hwaccel_args: []` from that camera and check the picture.
- **Least delay**: the Frigate UI plays over MSE. For WebRTC, open
  `https://<your-frigate-domain>/live/webrtc/webrtc.html?src=lsc` (Chrome for H265) or `?src=yy`,
  from the LAN. `lsc_h264` is re-encoded, so it is slower.
- PTZ is not configured in Frigate. The LSC camera only has ONVIF when it runs from its SD card, and
  ONVIF PTZ is reported as non-working on YYOS. Use the camera web page or Home Assistant instead.
- Retention: 3 days of motion, 14 days of alerts (person) and detections (cat). Change it in `record`.

## Fast live view

`cams.html` shows both cameras over WebRTC with almost no buffer. The compose file mounts it into
Frigate's web folder: open `https://<your-frigate-domain>/cams` from the LAN, after signing in to
Frigate. Copy it to `${CONFIG_ROOT}/frigate/` **before** updating the stack, otherwise Docker creates
a folder with that name. Frigate's own dashboard uses MSE, which buffers more, and by default it
refreshes a still picture once per minute when nothing moves.

By default this setup is live view only: recording, snapshots and person/cat detection are off. Set
`enabled: true` under `record`, `snapshots` and each camera's `detect` in `config.yml` to turn them on.

If the LSC camera is several seconds late even on this page, its internal frame queue is probably
stuck full: its log (`/var/log/messages`) keeps repeating `The frame list in the Chn reached the
limitation of frame depth!`. Rebooting the camera clears it (measured: 2.7 s before, about 0.5 s
after). Seen once (2026-12-23): after a night to day switch, the camera ran at about 23 fps instead of
15, too much for its CPU, and the queue filled up as soon as the stream was opened. The no-SD install
does this reboot by itself, see
`queue_watch.sh` in [`installer/no-sd`](../../installer/no-sd/README.md).
