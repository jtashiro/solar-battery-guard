"""Which Bluetooth adapter (ESPHome proxy or the HA host's own) serves the BM2 and the Renogy.

Publishes sensor.battery_ble_source_bm2 and sensor.battery_ble_source_renogy every 30 s.
State = the adapter HA currently prefers for the device; the "connected_via" attribute names the
adapter holding a connection slot for it at that moment (the devices are not always connected).
Read-only: it looks at HA's Bluetooth manager and never scans, subscribes or connects.

Needs pyscript with allow_all_imports and hass_is_global.
"""
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth.api import _get_manager

DEVICES = {"bm2": ("BM2", "50:54:7B:80:95:98"), "renogy": ("Renogy", "C4:D3:6A:69:18:CB")}


def adapter_label(source):
    scanner = bluetooth.async_scanner_by_source(hass, source)
    name = scanner.name if scanner else source
    kind = "Proxy" if "proxy" in name.lower() else "HA adapter"
    return "%s (%s)" % (kind, name.split(" (")[0])


@time_trigger("startup", "period(now, 30s)")
def battery_ble_source():
    allocations = _get_manager(hass).async_current_allocations() or []
    for key, (label, address) in DEVICES.items():
        info = bluetooth.async_last_service_info(hass, address, connectable=True)
        connected = None
        for alloc in allocations:
            if address in alloc.allocated:
                connected = adapter_label(alloc.source)
        heard_by = {}
        for found in bluetooth.async_scanner_devices_by_address(hass, address, connectable=False):
            heard_by[adapter_label(found.scanner.source)] = found.advertisement.rssi
        state.set(
            "sensor.battery_ble_source_%s" % key,
            value=adapter_label(info.source) if info else "not heard",
            new_attributes={
                "friendly_name": "%s Bluetooth source" % label,
                "icon": "mdi:bluetooth-connect",
                "rssi": info.rssi if info else None,
                "connected_via": connected,
                "heard_by": heard_by,
            },
        )
