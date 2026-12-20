"""Diagnostic binary sensor for the Intelite Bluetooth controller."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import DOMAIN, MODEL


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the diagnostic binary sensor for YAML configuration."""
    if discovery_info is not None:
        async_add_entities([InteliteDetected()])


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the diagnostic binary sensor for a config entry."""
    async_add_entities([InteliteDetected()])


class InteliteDetected(BinarySensorEntity):
    """Report whether the Intelite controller is currently detected."""

    _attr_has_entity_name = True
    _attr_translation_key = "controller_detected"
    _attr_unique_id = "dk_zd_04_detected"
    _attr_icon = "mdi:bluetooth"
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
        """Subscribe to diagnostic changes."""
        await super().async_added_to_hass()
        self._diagnostics = self.hass.data[DOMAIN]["diagnostics"]
        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_diagnostics_updated", self._handle_update
        ))

    @property
    def is_on(self):
        """Return whether the controller is detected and connectable."""
        return self._diagnostics.detected and self._diagnostics.connectable

    def _handle_update(self):
        """Publish the latest detection state."""
        self.async_write_ha_state()
