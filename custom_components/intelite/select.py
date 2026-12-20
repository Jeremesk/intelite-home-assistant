"""Select the Intelite effect with acknowledged writes and readback."""
import asyncio
import logging
from datetime import timedelta

from homeassistant.components.select import SelectEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.device_registry import DeviceInfo

from . import DOMAIN, MODEL

_LOGGER = logging.getLogger(__name__)


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the effect selector."""
    if discovery_info is not None:
        async_add_entities([InteliteMode()])


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the selector for a discovered controller."""
    async_add_entities([InteliteMode()])


class InteliteMode(SelectEntity):
    """Show acknowledged commands, then confirm them by reading Bluetooth."""

    _attr_has_entity_name = False
    _attr_name = "Mode guirlande Intelite"
    _attr_unique_id = "dk_zd_04_effect"
    _attr_options = ["Combinaison", "Vagues", "Séquentiel", "SloGo",
                     "Clignotement séquentiel", "Fondu", "Clignotement continu",
                     "Fixe couleurs auto"]
    _attr_icon = "mdi:light-flood-down"
    _attr_should_poll = False

    def __init__(self):
        """Initialize the reported state."""
        self._mode = None
        self._assumed = False
        self._generation = 0
        self._refresh_lock = asyncio.Lock()
        self._confirm_task = None
        self._read_unavailable = False

    @property
    def device_info(self) -> DeviceInfo:
        """Group this entity under the Intelite Bluetooth controller device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.hass.data[DOMAIN]["address"])},
            name="Intelite",
            manufacturer="Intelite",
            model=MODEL,
        )

    @property
    def current_option(self):
        """Return the reported or recently acknowledged mode."""
        return self._mode

    @property
    def assumed_state(self):
        """Mark an acknowledged command until the controller confirms it."""
        return self._assumed

    async def async_added_to_hass(self):
        """Subscribe to acknowledged writes and periodic readback."""
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_mode_updated", self._mode_accepted
        ))
        self.async_on_remove(async_track_time_interval(
            self.hass, self._async_refresh, timedelta(seconds=60)
        ))
        self.hass.async_create_task(self._async_refresh())

    @callback
    def _mode_accepted(self, mode):
        """Publish an acknowledged Bluetooth write immediately."""
        self._generation += 1
        self._mode = mode
        self._assumed = True
        self.async_write_ha_state()
        if self._confirm_task is not None:
            self._confirm_task.cancel()
        self._confirm_task = self.hass.async_create_task(
            self._confirm_after_delay(self._generation)
        )

    async def _confirm_after_delay(self, generation):
        """Allow the controller to apply the command before reading it."""
        await asyncio.sleep(2)
        if generation == self._generation:
            await self._async_refresh(confirm=True)

    async def _async_refresh(self, _now=None, *, confirm=False):
        """Read the controller and discard results superseded by a write."""
        async with self._refresh_lock:
            if self._assumed and not confirm:
                return
            generation = self._generation
            mode = await self.hass.data[DOMAIN]["read_current_mode"]()
            if generation != self._generation:
                return
            # Reflect the actual read result: None means the real mode is unknown.
            # Do not present a stale value as if it were the current controller state.
            self._mode = mode
            if mode is None and not self._read_unavailable:
                _LOGGER.warning("Impossible de lire le mode réel de la guirlande Intelite")
                self._read_unavailable = True
            elif mode is not None and self._read_unavailable:
                _LOGGER.info("Lecture du mode réel de la guirlande Intelite rétablie")
                self._read_unavailable = False
            self._assumed = False
            self.async_write_ha_state()

    async def async_will_remove_from_hass(self):
        """Cancel pending confirmation when removed."""
        if self._confirm_task is not None:
            self._confirm_task.cancel()
        await super().async_will_remove_from_hass()

    async def async_select_option(self, option):
        """Send the requested effect."""
        if option not in self._attr_options:
            raise HomeAssistantError("Mode Intelite inconnu.")
        await self.hass.services.async_call(
            DOMAIN, "set_mode", {"mode": option}, blocking=True
        )
