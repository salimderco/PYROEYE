#!/bin/sh
# Pulls the (non-MediaMTX-compliant) phone/IP-camera RTSP stream and re-publishes
# it into MediaMTX as ${STREAM_PATH}. Both legs are forced to RTSP-over-TCP:
#   - input : phones (SmartVision) are unreliable over UDP RTP on WiFi; TCP is
#             what actually connects (verified with ffprobe).
#   - output: MediaMTX is configured `rtspTransports: [tcp]`, so a default UDP
#             publish is rejected. TCP is mandatory here.
echo "FFmpeg bridge starting: ${RTSP_URL} -> rtsp://mediamtx:8554/${STREAM_PATH}"
while true; do
  # -use_wallclock_as_timestamps 1: SmartVision sends non-monotonic DTS (its RTP
  #   timestamps jump/reset), which with -c copy propagates to MediaMTX and makes
  #   the player freeze/stutter. Reassigning timestamps from arrival wall-clock
  #   yields a clean monotonic stream while still avoiding re-encode (CPU-only).
  # -fflags +genpts: regenerate PTS to match.
  ffmpeg -hide_banner -loglevel info \
    -rtsp_transport tcp \
    -use_wallclock_as_timestamps 1 \
    -fflags +genpts \
    -i "${RTSP_URL}" \
    -c copy \
    -rtsp_transport tcp \
    -f rtsp "rtsp://mediamtx:8554/${STREAM_PATH}"
  echo "FFmpeg exited ($?), retrying in 3s..."
  sleep 3
done
