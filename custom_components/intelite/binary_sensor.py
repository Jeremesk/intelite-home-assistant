"""Diagnostic binary sensor for recent Intelite communication."""
from datetime import datetime, timedelta, timezone

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval

from . import DOMAIN, MODEL


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the diagnostic binary sensor for YAML configuration."""
    if discovery_info is not None:
        async_add_entities([InteliteDetected()])


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the diagnostic binary sensor for a config entry."""
    async_add_entities([InteliteDetected()])


class InteliteDetected(BinarySensorEntity):
    """Report whether a recent GATT exchange succeeded."""

    _attr_has_entity_name = True
    _attr_translation_key = "controller_detected"
    _attr_unique_id = "dk_zd_04_detected"
    _attr_icon = "mdi:bluetooth-connect"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    @property
    def device_info(self) -> DeviceInfo:
        """Group this entity under the Intelite Bluetooth controller device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.hass.data[DOMAIN]["address"])},
            name="Intelite",
            manufacturer="Intelite",
            model=MODEL,
        )

    async def async_added_to_hass(self):
        """Subscribe to communication updates and expire them periodically."""
        await super().async_added_to_hass()
        self._diagnostics = self.hass.data[DOMAIN]["diagnostics"]
        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_diagnostics_updated", self._handle_update
        ))
        self.async_on_remove(async_track_time_interval(
            self.hass, self._async_poll, timedelta(seconds=30)
        ))
        self.hass.async_create_task(self._async_poll())

    async def _async_poll(self, _now=None):
        """Check the controller with a real GATT read."""
        await self.hass.data[DOMAIN]["read_current_mode"]()

    @property
    def is_on(self):
        """Return whether a GATT exchange succeeded in the last two minutes."""
        if not self._diagnostics or not self._diagnostics.last_success:
            return False
        try:
            last_success = datetime.fromisoformat(self._diagnostics.last_success)
        except ValueError:
            return False
        if last_success.tzinfo is None:
            last_success = last_success.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - last_success < timedelta(minutes=2)

    def _handle_update(self, _now=None):
        """Publish the latest communication state from any callback thread."""
        self.hass.add_job(self.async_write_ha_state)
