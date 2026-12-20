"""Local Bluetooth integration for Intelite DK-ZD-04 controllers."""
import asyncio
from contextlib import asynccontextmanager
import logging

from bleak import BleakClient
from bleak_retry_connector import establish_connection
import voluptuous as vol

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, discovery
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .diagnostics import InteliteDiagnostics
from .protocol import MODES, decode_mode, encode_mode

DOMAIN = "intelite"
_LOGGER = logging.getLogger(__name__)
SERVICE_UUID = "00001000-0000-1000-8000-00805f9b34fb"
MODEL_UUID = "00002a24-0000-1000-8000-00805f9b34fb"
CONTROL_UUID = "00001001-0000-1000-8000-00805f9b34fb"
MODEL = "DK-ZD-04(High)"

CONFIG_SCHEMA = vol.Schema({
    vol.Optional(DOMAIN): vol.Schema({
        vol.Required("address"): vol.All(
            cv.string, vol.Upper, vol.Match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
        ),
    }),
}, extra=vol.ALLOW_EXTRA)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Support the existing YAML configuration."""
    if DOMAIN not in config:
        return True
    if hass.config_entries.async_entries(DOMAIN):
        _LOGGER.warning("Configuration YAML Intelite ignorée au profit de l’entrée configurée")
        return True
    _async_setup_controller(hass, config[DOMAIN]["address"])
    hass.async_create_task(discovery.async_load_platform(hass, "select", DOMAIN, {}, config))
    hass.async_create_task(discovery.async_load_platform(hass, "sensor", DOMAIN, {}, config))
    hass.async_create_task(discovery.async_load_platform(hass, "binary_sensor", DOMAIN, {}, config))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a discovered controller."""
    _async_setup_controller(hass, entry.data["address"])
    await hass.config_entries.async_forward_entry_setups(
        entry, ["select", "sensor", "binary_sensor"]
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the controller and its callbacks."""
    if not await hass.config_entries.async_unload_platforms(
        entry, ["select", "sensor", "binary_sensor"]
    ):
        return False
    data = hass.data.pop(DOMAIN)
    for unsubscribe in data["unsubscribe"]:
        unsubscribe()
    from .legacy import LEGACY_SERVICES
    for service in ("set_mode", "set_waves", "get_mode", *LEGACY_SERVICES):
        hass.services.async_remove(DOMAIN, service)
    return True


@callback
def _async_setup_controller(hass: HomeAssistant, address: str) -> None:
    """Register the controller and its services."""
    lock = asyncio.Lock()
    seen = False
    diagnostics = InteliteDiagnostics()

    @callback
    def device_seen(info, change) -> None:
        nonlocal seen
        diagnostics.update_bluetooth(info)
        async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")
        if not seen:
            seen = True
            hass.bus.async_fire("intelite_available")

    @callback
    def device_gone(info) -> None:
        nonlocal seen
        seen = False
        diagnostics.mark_unavailable()
        async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")

    unsubscribe_seen = bluetooth.async_register_callback(
        hass, device_seen, {"address": address, "connectable": True},
        bluetooth.BluetoothScanningMode.PASSIVE,
    )
    unsubscribe_gone = bluetooth.async_track_unavailable(hass, device_gone, address, connectable=True)

    @asynccontextmanager
    async def connect(*, wait: bool = False):
        """Serialize GATT access and verify the target before use."""
        async with lock:
            info = None
            for attempt in range(13 if wait else 1):
                info = next((
                    item for item in bluetooth.async_discovered_service_info(hass, connectable=True)
                    if item.address.upper() == address
                    and SERVICE_UUID in [u.lower() for u in item.service_uuids]
                ), None)
                if info is not None:
                    break
                if wait and attempt < 12:
                    await asyncio.sleep(2)
            device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
            if info is None or device is None:
                raise HomeAssistantError("Guirlande Intelite indisponible par Bluetooth.")
            try:
                client = await establish_connection(BleakClient, device, info.name)
                try:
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
                    yield client
                finally:
                    # A failed disconnect must not hide a successful read/write
                    # or replace the original GATT exception.
                    if client.is_connected:
                        try:
                            await client.disconnect()
                        except Exception:
                            _LOGGER.debug(
                                "Déconnexion Bluetooth Intelite incomplète",
                                exc_info=True,
                            )
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(f"Connexion Intelite impossible : {err}") from err

    async def send_mode(mode: str) -> None:
        try:
            async with connect(wait=True) as client:
                await client.write_gatt_char(CONTROL_UUID, encode_mode(mode), response=True)
        except HomeAssistantError as err:
            diagnostics.record_error("write", err)
            async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")
            raise
        diagnostics.record_success("write")
        async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")
        async_dispatcher_send(hass, f"{DOMAIN}_mode_updated", mode)

    async def read_current_mode() -> str | None:
        try:
            async with connect() as client:
                value = await client.read_gatt_char(CONTROL_UUID)
        except HomeAssistantError as err:
            diagnostics.record_error("read", err)
            async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")
            _LOGGER.debug("Lecture du mode Intelite impossible : %s", err)
            return None
        diagnostics.record_success("read")
        async_dispatcher_send(hass, f"{DOMAIN}_diagnostics_updated")
        return decode_mode(bytes(value))

    async def set_mode(call: ServiceCall) -> None:
        await send_mode(call.data["mode"])

    async def set_waves(call: ServiceCall) -> None:
        await send_mode("Vagues")

    async def get_mode(call: ServiceCall) -> dict:
        return {"mode": await read_current_mode()}

    hass.data[DOMAIN] = {
        "address": address.upper(),
        "read_current_mode": read_current_mode,
        "diagnostics": diagnostics,
        "unsubscribe": [unsubscribe_seen, unsubscribe_gone],
    }
    hass.services.async_register(
        DOMAIN, "set_mode", set_mode, schema=vol.Schema({vol.Required("mode"): vol.In(MODES)})
    )
    hass.services.async_register(DOMAIN, "set_waves", set_waves)
    hass.services.async_register(DOMAIN, "get_mode", get_mode, supports_response=SupportsResponse.ONLY)

    from .legacy import register_legacy_services
    register_legacy_services(hass, address, lock, send_mode)
