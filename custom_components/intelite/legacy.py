"""Compatibility services for existing Intelite installations."""
import asyncio

from bleak import BleakClient
from bleak_retry_connector import establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from . import (
    DOMAIN, MODEL, MODEL_UUID, SERVICE_UUID, CONTROL_UUID,
    _async_request_active_scan,
)

LEGACY_SERVICES = (
    "read_control", "diagnose", "set_sequential", "set_combination",
    "set_fixe_auto", "test_slogo", "test_clignotement_sequentiel",
    "test_fondu", "test_clignotement_continu",
)


def register_legacy_services(hass, address, lock, send_mode):
    """Keep the previous service names available for automations and diagnostics."""
    async def diagnose(call: ServiceCall) -> dict:
        """Report Bluetooth discovery and the last successful GATT exchange."""
        await _async_request_active_scan(hass, duration=8)
        candidates = []
        for info in bluetooth.async_discovered_service_info(hass, connectable=False):
            uuids = [u.lower() for u in info.service_uuids]
            if info.address.upper() == address or "light" in (info.name or "").lower():
                candidates.append({
                    "name": (info.name or "").strip(),
                    "address": info.address,
                    "rssi": info.rssi,
                    "connectable": info.connectable,
                    "service_uuids": uuids,
                    **({
                        "manufacturer_data": {str(k): bytes(v).hex() for k, v in info.manufacturer_data.items()},
                        "service_data": {str(k): bytes(v).hex() for k, v in info.service_data.items()},
                    } if info.address.upper() == address else {}),
                })
        target = next(
            (item for item in candidates if item["address"].upper() == address),
            None,
        )
        diagnostics = hass.data.get(DOMAIN, {}).get("diagnostics")
        controller = diagnostics.as_dict() if diagnostics else {}
        controller.update({
            "detected": target is not None,
            "rssi": target["rssi"] if target else None,
            "connectable": target["connectable"] if target else None,
        })
        return {
            "connectable_scanners": bluetooth.async_scanner_count(hass, connectable=True),
            "controller": controller,
            "candidates": candidates,
        }

    async def read_control(call: ServiceCall) -> dict:
        """Read the controller value for effect identification."""
        async with lock:
            info = next((
                item for item in bluetooth.async_discovered_service_info(hass, connectable=True)
                if item.address.upper() == address
            ), None)
            device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
            if info is None or device is None:
                raise HomeAssistantError("Guirlande Intelite indisponible par Bluetooth.")
            try:
                client = await establish_connection(BleakClient, device, info.name)
                try:
                    if SERVICE_UUID not in [u.lower() for u in info.service_uuids]:
                        raise HomeAssistantError("Service Intelite introuvable.")
                    model_char = client.services.get_characteristic(MODEL_UUID)
                    if model_char is None:
                        raise HomeAssistantError("Caractéristique modèle Intelite introuvable.")
                    model = (await client.read_gatt_char(model_char)).decode(
                        "utf-8", errors="replace"
                    ).strip()
                    if model != MODEL:
                        raise HomeAssistantError(
                            f"Modèle Bluetooth inattendu : {model or 'non renseigné'}."
                        )
                    value = await client.read_gatt_char(CONTROL_UUID)
                    values = {"value": bytes(value).hex()}
                    values["gatt"] = [
                        {"service": str(service.uuid),
                         "characteristics": [{"uuid": str(char.uuid), "properties": list(char.properties)}
                                             for char in service.characteristics]}
                        for service in client.services
                    ]
                    try:
                        extra = await client.read_gatt_char("00001003-0000-1000-8000-00805f9b34fb")
                        values["1003"] = bytes(extra).hex()
                    except Exception as err:
                        values["1003_error"] = str(err)
                    notifications = []
                    subscribed = []
                    def received(sender, data):
                        notifications.append({"uuid": str(sender.uuid), "value": bytes(data).hex()})
                    for service in client.services:
                        for char in service.characteristics:
                            if "notify" in char.properties and char.uuid.lower() in (
                                "00001002-0000-1000-8000-00805f9b34fb",
                                "f000ffc1-0451-4000-b000-000000000000",
                                "f000ffc2-0451-4000-b000-000000000000",
                            ):
                                try:
                                    await client.start_notify(char, received)
                                    subscribed.append(char)
                                except Exception as err:
                                    values.setdefault("notify_errors", []).append(str(err))
                    if subscribed:
                        await asyncio.sleep(3)
                    for char in subscribed:
                        try:
                            await client.stop_notify(char)
                        except Exception:
                            pass
                    values["notifications"] = notifications
                    return values
                finally:
                    try:
                        if client.is_connected:
                            await client.disconnect()
                    except Exception:
                        # Preserve the diagnostic payload if disconnect fails.
                        pass
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(f"Lecture Bluetooth Intelite impossible : {err}") from err

    hass.services.async_register(
        DOMAIN, "read_control", read_control, supports_response=SupportsResponse.ONLY
    )
    def mode_handler(mode):
        async def handle(call: ServiceCall):
            await send_mode(mode)
        return handle

    aliases = {
        "set_sequential": "Séquentiel",
        "set_combination": "Combinaison",
        "set_fixe_auto": "Fixe couleurs auto",
        "test_slogo": "SloGo",
        "test_clignotement_sequentiel": "Clignotement séquentiel",
        "test_fondu": "Fondu",
        "test_clignotement_continu": "Clignotement continu",
    }
    for service, mode in aliases.items():
        hass.services.async_register(DOMAIN, service, mode_handler(mode))
    hass.services.async_register(
        DOMAIN, "diagnose", diagnose, supports_response=SupportsResponse.ONLY
    )
