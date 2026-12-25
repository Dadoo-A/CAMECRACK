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
- PTZ is not configured in Frigate itself (see [Moving the cameras](#moving-the-cameras-from-the-page)). The LSC camera only has ONVIF when it runs from its SD card, and
  ONVIF PTZ is reported as non-working on YYOS. Use the camera web page or Home Assistant instead.
- Retention: 3 days of motion, 14 days of alerts (person) and detections (cat). Change it in `record`.

## Sign in with Pocket ID

Optional, through NPMplus and Tinyauth, without turning Frigate's own login off: see
[`pocket-id.md`](pocket-id.md).

## Fast live view

`cams.html` shows both cameras over WebRTC with almost no buffer. The compose file mounts it into
Frigate's web folder: open `https://<your-frigate-domain>/cams` from the LAN, after signing in to
Frigate. Copy it to `${CONFIG_ROOT}/frigate/` **before** updating the stack, otherwise Docker creates
a folder with that name. Frigate's own dashboard uses MSE, which buffers more, and by default it
refreshes a still picture once per minute when nothing moves.

WebRTC video goes straight to port 8555 of the host, not through the reverse proxy. Where that port
cannot be reached, as over some VPNs, the page waits 3 seconds, then plays the same video through the
reverse proxy (MSE), slightly later than WebRTC. No extra port to open.

The **Private mode** button (Frigate admins only) turns both cameras off in Frigate: every open page
hides the picture and stops its stream, Frigate's dashboard follows, and the state survives a restart.
It does not move the cameras by itself: a companion app on the PC listens to this state and
tilts them down, so with the PC off they keep facing the room. go2rtc still serves the streams to
signed-in users who open them directly.

After replacing `cams.html`, restart the container: Docker may keep serving the old file.

## Moving the cameras from the page

The **Move** button of `/cams` opens arrows for each camera, sized for a phone: tap for one step, hold to
keep going, house for the center. `ptz.py` does the moving, in the `ptz` service of the compose file, so it
works with the PC off. It accepts Frigate admins only, and refuses a camera in private mode.

1. Copy `ptz.py` to `${CONFIG_ROOT}/frigate/` **before** updating the stack, like `cams.html`.
2. Add the stack variable `LSC_WEB_PASSWORD`, then update the stack.
3. Reverse proxy: send the exact path `/ptz` to `127.0.0.1:8972`, with the same access list as Frigate.

Until all three are done the button stays hidden. The LSC does not tell its position: a move made here is
unknown to a companion app on the PC, which brings that camera back to the last place it knew after private mode.
The YY comes back exactly.

By default this setup is live view only: recording, snapshots and person/cat detection are off. Set
`enabled: true` under `record`, `snapshots` and each camera's `detect` in `config.yml` to turn them on.

If the LSC camera is several seconds late even on this page, its internal frame queue is probably
stuck full: its log (`/var/log/messages`) keeps repeating `The frame list in the Chn reached the
limitation of frame depth!`. Rebooting the camera clears it (measured: 2.7 s before, about 0.5 s
after). Seen once (2026-12-23): after a night to day switch, the camera ran at about 23 fps instead of
15, too much for its CPU, and the queue filled up as soon as the stream was opened. The no-SD install
does this reboot by itself, see
`queue_watch.sh` in [`installer/no-sd`](../../installer/no-sd/README.md).
