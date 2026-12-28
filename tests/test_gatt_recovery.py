"""Exercise real service handlers with simulated Home Assistant and GATT clients."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, Mock, call, patch


COMPONENT_PATH = Path(__file__).resolve().parents[1] / "custom_components/intelite"
ADDRESS = "AA:BB:CC:DD:EE:FF"


class HomeAssistantError(Exception):
    pass


class FakeServices:
    def __init__(self):
        self.handlers = {}

    def async_register(self, domain, service, handler, **kwargs):
        self.handlers[domain, service] = handler

    async def call(self, service, **data):
        return await self.handlers["intelite", service](types.SimpleNamespace(data=data))


def load_integration(bluetooth):
    """Load an isolated copy of the real integration with only its imports stubbed."""
    names = (
        "homeassistant", "homeassistant.components", "homeassistant.core",
        "homeassistant.exceptions", "homeassistant.helpers",
        "homeassistant.helpers.config_validation", "homeassistant.helpers.discovery",
        "homeassistant.helpers.dispatcher", "homeassistant.config_entries",
        "bleak", "bleak_retry_connector",
    )
    modules = {name: types.ModuleType(name) for name in names}
    for name in ("homeassistant", "homeassistant.components", "homeassistant.helpers"):
        modules[name].__path__ = []
    modules["homeassistant.components"].bluetooth = bluetooth
    modules["homeassistant.components.bluetooth"] = bluetooth
    core = modules["homeassistant.core"]
    core.HomeAssistant = object
    core.ServiceCall = object
    core.SupportsResponse = types.SimpleNamespace(ONLY="only")
    core.callback = lambda func: func
    modules["homeassistant.exceptions"].HomeAssistantError = HomeAssistantError
    modules["homeassistant.helpers.config_validation"].string = str
    modules["homeassistant.config_entries"].ConfigEntry = object
    modules["homeassistant.helpers.dispatcher"].async_dispatcher_send = Mock()
    modules["bleak"].BleakClient = object
    modules["bleak_retry_connector"].establish_connection = AsyncMock()
    modules["bleak_retry_connector"].clear_cache = AsyncMock(return_value=True)
    modules["voluptuous"] = MagicMock()

    spec = importlib.util.spec_from_file_location(
        "_intelite_gatt_test", COMPONENT_PATH / "__init__.py",
        submodule_search_locations=[str(COMPONENT_PATH)],
    )
    module = importlib.util.module_from_spec(spec)
    hass = types.SimpleNamespace(data={}, services=FakeServices(), bus=Mock())
    # Restore sys.modules so this suite does not interfere with test_select's stubs.
    with patch.dict(sys.modules, {**modules, spec.name: module}):
        spec.loader.exec_module(module)
        module._async_setup_controller(hass, ADDRESS)
    return module, hass


class GattRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bluetooth = types.ModuleType("homeassistant.components.bluetooth")
        self.bluetooth.BluetoothScanningMode = types.SimpleNamespace(PASSIVE="passive")
        self.bluetooth.async_register_callback = Mock(return_value=lambda: None)
        self.bluetooth.async_track_unavailable = Mock(return_value=lambda: None)
        self.bluetooth.async_request_active_scan = AsyncMock()
        self.bluetooth.async_scanner_count = Mock(return_value=1)
        self.bluetooth.async_discovered_service_info = Mock(return_value=[])
        self.device = object()
        self.bluetooth.async_ble_device_from_address = Mock(return_value=self.device)
        self.integration, self.hass = load_integration(self.bluetooth)
        self.info = types.SimpleNamespace(
            address=ADDRESS, name="Intelite", service_uuids=[self.integration.SERVICE_UUID],
            rssi=-60, connectable=True, manufacturer_data={}, service_data={},
        )
        self.bluetooth.async_discovered_service_info.return_value = [self.info]
        self.connect = self.integration.establish_connection
        self.clear_cache = self.integration.clear_cache
        self.diagnostics = self.hass.data["intelite"]["diagnostics"]
        self.service = self.hass.services.call

    def client(self, *, control=True, model=True, reported_model=None):
        integration = self.integration
        client = Mock()
        client.is_connected = True
        model_char = object() if model else None
        control_char = object() if control else None
        characteristics = {integration.MODEL_UUID: model_char, integration.CONTROL_UUID: control_char}
        client.services.get_characteristic.side_effect = characteristics.get

        async def read(characteristic):
            if model_char is not None and characteristic is model_char:
                return (reported_model or integration.MODEL).encode()
            if control_char is not None and characteristic is control_char:
                return integration.encode_mode("Vagues")
            raise AssertionError("Unexpected characteristic read")

        async def disconnect():
            client.is_connected = False

        client.read_gatt_char = AsyncMock(side_effect=read)
        client.write_gatt_char = AsyncMock()
        client.disconnect = AsyncMock(side_effect=disconnect)
        return client, control_char

    def assert_cache_retry(self):
        self.assertEqual(self.connect.await_args_list, [
            call(self.integration.BleakClient, self.device, self.info.name, use_services_cache=True),
            call(self.integration.BleakClient, self.device, self.info.name, use_services_cache=False),
        ])
        self.clear_cache.assert_awaited_once_with(ADDRESS)

    async def test_healthy_connection_never_refreshes_cache(self):
        client, control = self.client()
        self.connect.return_value = client
        await self.service("set_mode", mode="Fondu")
        client.write_gatt_char.assert_awaited_once_with(
            control, self.integration.encode_mode("Fondu"), response=True,
        )
        client.disconnect.assert_awaited_once()
        self.clear_cache.assert_not_awaited()
        self.bluetooth.async_request_active_scan.assert_not_awaited()
        self.assertEqual(self.diagnostics.as_dict()["last_operation"], "write")

    async def test_missing_control_recovers_once_and_writes_only_to_fresh_client(self):
        stale, _ = self.client(control=False)
        fresh, control = self.client()
        self.connect.side_effect = [stale, fresh]

        async def clear_after_disconnect(address):
            self.assertFalse(stale.is_connected)
            return True

        self.clear_cache.side_effect = clear_after_disconnect
        await self.service("set_mode", mode="Fondu")
        self.assert_cache_retry()
        self.bluetooth.async_request_active_scan.assert_awaited_once_with(self.hass, duration=2)
        stale.disconnect.assert_awaited_once()
        stale.write_gatt_char.assert_not_awaited()
        fresh.write_gatt_char.assert_awaited_once_with(
            control, self.integration.encode_mode("Fondu"), response=True,
        )
        fresh.disconnect.assert_awaited_once()
        self.assertIsNone(self.diagnostics.as_dict()["last_error"])

    async def test_read_recovers_even_when_model_characteristic_is_temporarily_missing(self):
        stale, _ = self.client(control=False)
        fresh, control = self.client(model=False)
        self.connect.side_effect = [stale, fresh]
        self.assertEqual(await self.service("get_mode"), {"mode": "Vagues"})
        self.assert_cache_retry()
        fresh.read_gatt_char.assert_awaited_once_with(control)
        self.assertEqual(self.diagnostics.as_dict()["last_operation"], "read")

    async def test_second_missing_control_is_bounded_and_reports_error(self):
        stale, _ = self.client(control=False)
        still_stale, _ = self.client(control=False)
        self.connect.side_effect = [stale, still_stale]
        self.assertEqual(await self.service("get_mode"), {"mode": None})
        self.assert_cache_retry()
        for client in (stale, still_stale):
            client.disconnect.assert_awaited_once()
            client.read_gatt_char.assert_not_awaited()
            client.write_gatt_char.assert_not_awaited()
        self.assertIn("commande Intelite introuvable", self.diagnostics.as_dict()["last_error"])

    async def test_wrong_model_still_rejected_without_write_or_retry(self):
        client, _ = self.client(reported_model="Other controller")
        self.connect.return_value = client
        with self.assertRaisesRegex(HomeAssistantError, "Modèle Bluetooth inattendu"):
            await self.service("set_waves")
        self.connect.assert_awaited_once()
        client.write_gatt_char.assert_not_awaited()
        client.disconnect.assert_awaited_once()
        self.clear_cache.assert_not_awaited()

    async def test_older_home_assistant_retries_without_active_scan_api(self):
        del self.bluetooth.async_request_active_scan
        stale, _ = self.client(control=False)
        fresh, _ = self.client()
        self.connect.side_effect = [stale, fresh]
        self.assertEqual(await self.service("get_mode"), {"mode": "Vagues"})
        self.assert_cache_retry()

    async def test_failed_optional_scan_does_not_prevent_recovery(self):
        self.bluetooth.async_request_active_scan.side_effect = RuntimeError("Scanner busy")
        stale, _ = self.client(control=False)
        fresh, _ = self.client()
        self.connect.side_effect = [stale, fresh]
        self.assertEqual(await self.service("get_mode"), {"mode": "Vagues"})
        self.assert_cache_retry()

    async def test_retry_still_works_when_backend_has_no_cache_to_clear(self):
        self.clear_cache.return_value = False
        stale, _ = self.client(control=False)
        fresh, _ = self.client()
        self.connect.side_effect = [stale, fresh]
        self.assertEqual(await self.service("get_mode"), {"mode": "Vagues"})
        self.assert_cache_retry()

    async def test_recovery_stops_if_controller_is_not_rediscovered(self):
        stale, _ = self.client(control=False)
        self.connect.return_value = stale
        self.bluetooth.async_discovered_service_info.side_effect = [[self.info]] + [[]] * 13
        with patch.object(self.integration.asyncio, "sleep", new=AsyncMock()) as sleep:
            self.assertEqual(await self.service("get_mode"), {"mode": None})
        self.assertEqual(sleep.await_count, 12)
        self.connect.assert_awaited_once()
        self.clear_cache.assert_awaited_once_with(ADDRESS)
        self.assertIn("indisponible par Bluetooth", self.diagnostics.as_dict()["last_error"])

    async def test_recovery_waits_for_rediscovery(self):
        stale, _ = self.client(control=False)
        fresh, _ = self.client()
        self.connect.side_effect = [stale, fresh]
        self.bluetooth.async_discovered_service_info.side_effect = [[self.info], [], [self.info]]
        with patch.object(self.integration.asyncio, "sleep", new=AsyncMock()) as sleep:
            self.assertEqual(await self.service("get_mode"), {"mode": "Vagues"})
        sleep.assert_awaited_once_with(2)
        self.assert_cache_retry()

    async def test_diagnose_remains_available_without_active_scan_api(self):
        del self.bluetooth.async_request_active_scan
        result = await self.service("diagnose")
        self.assertEqual(result["connectable_scanners"], 1)
        self.assertTrue(result["controller"]["detected"])
        self.assertEqual(result["controller"]["rssi"], -60)
        self.assertEqual(result["candidates"][0]["address"], ADDRESS)

    async def test_diagnose_uses_active_scan_when_available(self):
        result = await self.service("diagnose")
        self.bluetooth.async_request_active_scan.assert_awaited_once_with(self.hass, duration=8)
        self.assertTrue(result["controller"]["detected"])


if __name__ == "__main__":
    unittest.main()
