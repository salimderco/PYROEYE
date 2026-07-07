# ============================================================================
# run.ps1 - start the whole PyroEye surveillance + fire-safety platform.
# Each long-running service opens in its OWN window so you can watch/close it.
#
#   >>> EDIT THESE TWO LINES whenever your network changes <<<
# ============================================================================
$CAMERA_URL = "rtsp://admin:admin@192.168.1.2:1935"   # phone camera RTSP URL
$PC_IP      = "192.168.1.5"                            # this PC's Wi-Fi IP
# ----------------------------------------------------------------------------
$ROOT = "C:\Users\PC\Desktop\surveillance-v2"

Write-Host "Cleaning up any stray services + orphaned loops..." -ForegroundColor Cyan
# Kill leftover service processes AND any orphaned bash while-loops (these cause
# duplicate publishers that make cam1 freeze / go black).
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -match 'bash|sh\.exe' -and $_.CommandLine -match 'main\.py|8554/cam1|admin@192' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Get-Process python, ffmpeg -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2

Write-Host "1/6  Starting core stack (Docker: mosquitto, mediamtx, backend)..." -ForegroundColor Cyan
Set-Location $ROOT
docker compose up -d | Out-Null

Write-Host "      waiting for backend..." -ForegroundColor DarkGray
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
  try { if ((Invoke-RestMethod "http://127.0.0.1:8000/healthz" -TimeoutSec 3).status -eq "ok") { $ok = $true; break } } catch {}
  Start-Sleep 2
}
if (-not $ok) { Write-Host "Backend did not come up - is Docker Desktop running?" -ForegroundColor Red; return }
Write-Host "      backend OK" -ForegroundColor Green

function Start-Svc($title, $cmd) {
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='$title'; $cmd"
}

Write-Host "2/6  Camera bridge (TCP copy -> cam1: near-zero CPU, no packet loss)..." -ForegroundColor Cyan
# TCP = reliable (no packet loss), so no re-encode needed. Stream-copy uses almost
# no CPU, so video delivery stays smooth even while the YOLO models max the CPU.
Start-Svc "BRIDGE" "while (`$true) { ffmpeg -loglevel warning -rtsp_transport tcp -analyzeduration 10000000 -probesize 10000000 -i '$CAMERA_URL' -an -c copy -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/cam1; Start-Sleep 2 }"
Start-Sleep 6

# OPENCV_FFMPEG_LOGLEVEL=8 (fatal) silences the harmless '[h264] error while
# decoding MB' console spam from OpenCV's decoder — detection is unaffected.
Write-Host "3/6  Person/Vehicle detection..." -ForegroundColor Cyan
Start-Svc "AI-person-vehicle" "Set-Location '$ROOT\services\ai-inference'; `$env:OPENCV_FFMPEG_LOGLEVEL=8; while (`$true) { python main.py; Start-Sleep 3 }"

Write-Host "4/6  Fire/Smoke detection..." -ForegroundColor Cyan
Start-Svc "FIRE-SMOKE" "Set-Location '$ROOT\services\fire-detection'; `$env:OPENCV_FFMPEG_LOGLEVEL=8; while (`$true) { python main.py; Start-Sleep 3 }"

Write-Host "5/6  Sensor service (DHT11)..." -ForegroundColor Cyan
Start-Svc "SENSORS" "Set-Location '$ROOT\services\sensor-service'; while (`$true) { python main.py; Start-Sleep 3 }"

Write-Host "6/6  Flutter app (Chrome, http://localhost:5000)..." -ForegroundColor Cyan
Start-Svc "FLUTTER-APP" "Set-Location '$ROOT\flutter_app'; flutter run -d chrome --web-port=5000"

Write-Host ""
Write-Host "All services launching in separate windows." -ForegroundColor Green
Write-Host "App: http://localhost:5000   login: admin / admin" -ForegroundColor Green
Write-Host "If the ESP buzzer is stuck or the IP changed, run:  .\flash-esp.ps1" -ForegroundColor Yellow
