"""Tests for the Intelite select entity state handling.

These tests use small Home Assistant stubs so the state machine can be tested
without installing Home Assistant or connecting to a Bluetooth controller.
Run with: python3 -m unittest discover -s tests
"""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


def _install_home_assistant_stubs():
    """Install only the Home Assistant interfaces imported by select.py."""
    modules = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.select": types.ModuleType("homeassistant.components.select"),
        "homeassistant.core": types.ModuleType("homeassistant.core"),
        "homeassistant.exceptions": types.ModuleType("homeassistant.exceptions"),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.dispatcher": types.ModuleType(
            "homeassistant.helpers.dispatcher"
        ),
        "homeassistant.helpers.event": types.ModuleType("homeassistant.helpers.event"),
        "homeassistant.helpers.device_registry": types.ModuleType(
            "homeassistant.helpers.device_registry"
        ),
        "custom_components": types.ModuleType("custom_components"),
        "custom_components.intelite": types.ModuleType("custom_components.intelite"),
    }
    modules["homeassistant"].__path__ = []
    modules["homeassistant.components"].__path__ = []
    modules["homeassistant.helpers"].__path__ = []
    modules["custom_components"].__path__ = []
    modules["custom_components.intelite"].__path__ = []
    modules["custom_components.intelite"].DOMAIN = "intelite"
    modules["custom_components.intelite"].MODEL = "DK-ZD-04(High)"

    class SelectEntity:
        async def async_added_to_hass(self):
            pass

        async def async_will_remove_from_hass(self):
            pass

        def async_write_ha_state(self):
            self.write_count = getattr(self, "write_count", 0) + 1

        def async_on_remove(self, callback):
            pass

    class DeviceInfo(dict):
        pass

    class HomeAssistantError(Exception):
        pass

    modules["homeassistant.components.select"].SelectEntity = SelectEntity
    modules["homeassistant.core"].callback = lambda func: func
    modules["homeassistant.exceptions"].HomeAssistantError = HomeAssistantError
    modules["homeassistant.helpers.device_registry"].DeviceInfo = DeviceInfo
    modules["homeassistant.helpers.dispatcher"].async_dispatcher_connect = (
        lambda *args, **kwargs: (lambda: None)
    )
    modules["homeassistant.helpers.event"].async_track_time_interval = (
        lambda *args, **kwargs: (lambda: None)
    )
    sys.modules.update(modules)


_install_home_assistant_stubs()
_SELECT_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components/intelite/select.py"
)
_spec = importlib.util.spec_from_file_location(
    "custom_components.intelite.select", _SELECT_PATH
)
select_module = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = select_module
_spec.loader.exec_module(select_module)
InteliteMode = select_module.InteliteMode


class FakeTask:
    def __init__(self, coroutine):
        self.coroutine = coroutine
        self.cancelled = False
        self.coroutine.close()

    def cancel(self):
        self.cancelled = True
        self.coroutine.close()


class FakeServices:
    async def async_call(self, *args, **kwargs):
        pass


class FakeHass:
    def __init__(self, reader):
        self.data = {"intelite": {"address": "44:A6:E5:16:9A:08",
                                  "read_current_mode": reader}}
        self.services = FakeServices()
        self.tasks = []

    def async_create_task(self, coroutine):
        task = FakeTask(coroutine)
        self.tasks.append(task)
        return task


class InteliteModeTests(unittest.IsolatedAsyncioTestCase):
    def make_entity(self, reader=None):
        if reader is None:
            reader = AsyncMock(return_value="Vagues")
        entity = InteliteMode()
        entity.hass = FakeHass(reader)
        entity.write_count = 0
        return entity, reader

    def test_device_info_identifies_controller(self):
        entity, _ = self.make_entity()
        info = entity.device_info
        self.assertEqual(info["name"], "Intelite")
        self.assertEqual(info["manufacturer"], "Intelite")
        self.assertEqual(info["model"], "DK-ZD-04(High)")
        self.assertEqual(info["identifiers"], {("intelite", "44:A6:E5:16:9A:08")})

    def test_selection_is_published_immediately_as_assumed(self):
        entity, _ = self.make_entity()
        entity._mode_accepted("Fondu")
        self.assertEqual(entity.current_option, "Fondu")
        self.assertTrue(entity.assumed_state)
        self.assertEqual(entity.write_count, 1)
        self.assertEqual(len(entity.hass.tasks), 1)

    async def test_periodic_refresh_does_not_overwrite_pending_selection(self):
        entity, reader = self.make_entity()
        entity._mode_accepted("Fondu")
        await entity._async_refresh()
        reader.assert_not_awaited()
        self.assertEqual(entity.current_option, "Fondu")
        self.assertTrue(entity.assumed_state)

    async def test_successful_read_confirms_real_mode(self):
        entity, reader = self.make_entity()
        entity._mode_accepted("Fondu")
        await entity._async_refresh(confirm=True)
        reader.assert_awaited_once_with()
        self.assertEqual(entity.current_option, "Vagues")
        self.assertFalse(entity.assumed_state)

    async def test_unavailable_read_clears_stale_mode(self):
        entity, _ = self.make_entity()
        entity._mode = "Fondu"
        entity._assumed = True
        entity.hass.data["intelite"]["read_current_mode"] = AsyncMock(return_value=None)
        await entity._async_refresh(confirm=True)
        self.assertIsNone(entity.current_option)
        self.assertFalse(entity.assumed_state)
        self.assertTrue(entity._read_unavailable)

    async def test_read_result_superseded_by_new_selection_is_discarded(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def delayed_reader():
            started.set()
            await release.wait()
            return "Vagues"

        entity, _ = self.make_entity(delayed_reader)
        refresh = asyncio.create_task(entity._async_refresh())
        await started.wait()
        entity._mode_accepted("Fondu")
        release.set()
        await refresh
        self.assertEqual(entity.current_option, "Fondu")
        self.assertTrue(entity.assumed_state)

    async def test_confirmation_reads_after_delay_for_current_generation(self):
        entity, _ = self.make_entity()
        refresh = AsyncMock()
        entity._async_refresh = refresh
        with patch.object(select_module.asyncio, "sleep", new=AsyncMock()):
            await entity._confirm_after_delay(0)
        refresh.assert_awaited_once_with(confirm=True)

    async def test_old_confirmation_does_not_refresh_after_new_selection(self):
        entity, _ = self.make_entity()
        refresh = AsyncMock()
        entity._async_refresh = refresh
        entity._generation = 2
        with patch.object(select_module.asyncio, "sleep", new=AsyncMock()):
            await entity._confirm_after_delay(1)
        refresh.assert_not_awaited()

    async def test_removal_cancels_pending_confirmation(self):
        entity, _ = self.make_entity()
        entity._mode_accepted("Fondu")
        task = entity._confirm_task
        await entity.async_will_remove_from_hass()
        self.assertTrue(task.cancelled)


if __name__ == "__main__":
    unittest.main()
