# CLAUDE.md - solar-battery-guard

## Pending task: replace the Solar Battery Monitor firmware with a Bluetooth proxy

Replace the firmware on the "Solar Battery Monitor" ESP32 with a dedicated Bluetooth proxy, flashing it over the air.
Use the ESPHome tooling on this machine and the existing ESPHome `secrets.yaml`.

### Context
- The device is an ESP32 CYD board (esp32dev, no PSRAM) running ESPHome node `solar-battery-monitor` at 192.168.1.89.
  It is currently a display-only viewer (`esphome/solar_battery_monitor.yaml`). That function is no longer wanted:
  the same information is available in Home Assistant.
- After the flash the board will be moved to the mining shed, next to the battery bank. Its job is to proxy Bluetooth LE
  to Home Assistant for two devices that Home Assistant's own Bluetooth adapters hear only weakly:
  - BM2 battery monitor, MAC `50:54:7B:80:95:98` (about -83 dBm from the HA host)
  - Renogy controller `BT-TH-6A6918CB`, MAC `C4:D3:6A:69:18:CB` (about -75 dBm)
- Home Assistant runs on ryzen901.local (192.168.1.158).
- The other ESP32 in this project, `solar-battery-guard` (in the shed), already tried `bluetooth_proxy` and crashed at BLE init
  because of heap shortage (see the NOTE in `esphome/solar-battery-guard.yaml` and the README section "Why there's no on-device
  Bluetooth proxy"); the bootloader's OTA rollback undid the flash. This board will run no display, so the proxy is expected to
  work, but that is unproven.

### Steps
1. Make sure `esphome/secrets.yaml` has: `wifi_ssid`, `wifi_password`, `ap_password`, `monitor_api_encryption_key`,
   `monitor_ota_password`. Do NOT print secret values in the transcript and do not create new secrets. If any are missing, stop and tell the user.
2. Use `esphome/solar_battery_proxy.yaml` (full contents below; create it if it is missing). Do not modify
   `solar_battery_monitor.yaml` or `solar-battery-guard.yaml`.
3. Run `esphome config` and fix any errors for the installed ESPHome version (the old config was built with 2026.2.4). Then compile.
4. Before flashing, confirm 192.168.1.89 answers a ping and that `esphome logs esphome/solar_battery_proxy.yaml --device 192.168.1.89`
   can reach it. Then flash over the air: `esphome run esphome/solar_battery_proxy.yaml --device 192.168.1.89 --no-logs`.
   Watch the logs for 2 minutes.
5. Success means: the board rejoins Wi-Fi on its own (same credentials as before), shows BLE tracker / Bluetooth proxy activity with
   no reboot loop, and no "OTA rollback detected" message. If the new firmware crashes during BLE init, the bootloader rolls back to the
   old monitor firmware: report that exactly, with the log lines, and stop. Do not retry with tweaked settings without telling the user first.
6. If the proxy runs, tell the user it is ready to be moved to the shed. Report the IP and Wi-Fi RSSI from the logs.
7. If it fails to join Wi-Fi, the board creates a "Solar Battery Proxy Fallback" hotspot (password = `ap_password`). Tell the user;
   do not try to fix it by changing secrets.

### Rules
- Only the board at 192.168.1.89 is flashed. Nothing else on the network.
- Do not touch Home Assistant from this session. The HA side (adopting the new device, removing the old monitor entities, dashboard
  cleanup) is handled separately on another machine.
- End with a short summary: ESPHome version, compile result, flash result, log excerpt, and anything unexpected.
- To return to the display firmware later: flash `esphome/solar_battery_monitor.yaml` the same way.

### esphome/solar_battery_proxy.yaml

```yaml
# Dedicated Bluetooth proxy for the shed battery bank (BM2 + Renogy). Does nothing else.
# Flash a bare ESP32 (ideally PSRAM: ESP32-S3 or WROVER) and mount it near the batteries.
# Reuses the existing secrets.yaml keys of the Solar Battery Monitor it replaces (wifi_ssid, wifi_password, ap_password,
# monitor_api_encryption_key, monitor_ota_password), so Wi-Fi, the API key and the OTA password stay the same.
# Replaces solar_battery_monitor.yaml on the same ESP32 (192.168.1.89): flash it over the air, then move the board to the shed.
substitutions:
  name: solar-battery-proxy
  friendly_name: "Solar Battery Proxy"

esphome:
  name: ${name}
  friendly_name: ${friendly_name}
  comment: "Bluetooth proxy near the battery bank (BM2 50:54:7B:80:95:98, Renogy C4:D3:6A:69:18:CB)"

esp32:
  board: esp32dev            # this board is the CYD (no PSRAM); ESP32-S3: board: esp32-s3-devkitc-1 + the psram block
  framework:
    type: esp-idf            # recommended by ESPHome for bluetooth_proxy

# psram:                      # uncomment on boards that have it
#   mode: octal               # (quad on WROVER) - frees internal heap for the BLE stack

logger:
  level: INFO

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password
  power_save_mode: none      # required for reliable BLE + Wi-Fi coexistence
  ap:
    ssid: "${friendly_name} Fallback"
    password: !secret ap_password

captive_portal:

api:
  encryption:
    key: !secret monitor_api_encryption_key

ota:
  platform: esphome
  password: !secret monitor_ota_password

esp32_ble_tracker:
  scan_parameters:
    active: true             # the BM2 and the Renogy need active scans to answer
    interval: 320ms          # default; with window = interval the radio listens all the time
    window: 300ms            # keep slightly below interval so Wi-Fi still gets airtime

bluetooth_proxy:
  active: true               # lets HA connect through the proxy (BM2 / Renogy integrations need this)
  connection_slots: 3        # BM2 + Renogy + one spare; default is 3

sensor:
  - platform: wifi_signal
    name: "WiFi Signal"
    update_interval: 60s
    entity_category: diagnostic

text_sensor:
  - platform: wifi_info
    ip_address:
      name: "IP Address"
```
