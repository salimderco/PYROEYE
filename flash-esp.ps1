# ============================================================================
# flash-esp.ps1 - reflash the ESP32-C3 alert node.
# Run this when the buzzer is stuck or after a network/IP change.
# IMPORTANT: close the Arduino IDE first (it holds COM3 and the flash will fail).
# ============================================================================
$cli    = "C:\Users\PC\AppData\Local\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
$sketch = "C:\Users\PC\Desktop\surveillance-v2\services\esp32\surveillance_alert"
$fqbn   = "esp32:esp32:esp32c3:CDCOnBoot=cdc"

Write-Host "Compiling..." -ForegroundColor Cyan
& $cli compile --fqbn $fqbn $sketch
if ($LASTEXITCODE -ne 0) { Write-Host "COMPILE FAILED" -ForegroundColor Red; exit 1 }

Write-Host "Uploading to COM3 (close Arduino IDE if this hangs)..." -ForegroundColor Cyan
& $cli upload -p COM3 --fqbn $fqbn $sketch
if ($LASTEXITCODE -ne 0) { Write-Host "UPLOAD FAILED - is COM3 free? Close Arduino IDE / serial monitors." -ForegroundColor Red; exit 1 }

Write-Host "DONE. ESP beeps 3x (self-test) then goes quiet and connects to the broker." -ForegroundColor Green
