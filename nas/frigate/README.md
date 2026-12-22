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
- The LSC camera delivers fewer frames than its nominal 15 fps (about 7 to 10 measured). This is
  enough for detection (5 fps), but its recordings can look jerky.
- PTZ is not configured in Frigate. The LSC camera only has ONVIF when it runs from its SD card, and
  ONVIF PTZ is reported as non-working on YYOS. Use the camera web page or Home Assistant instead.
- Retention: 3 days of motion, 14 days of alerts (person) and detections (cat). Change it in `record`.
