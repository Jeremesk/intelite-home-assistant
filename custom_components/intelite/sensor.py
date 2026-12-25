"""Diagnostic sensors for the Intelite Bluetooth controller."""
from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import DOMAIN, MODEL


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up diagnostic sensors for YAML configuration."""
    if discovery_info is not None:
        async_add_entities([InteliteRSSI(), InteliteLastCommunication()])


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up diagnostic sensors for a config entry."""
    async_add_entities([InteliteRSSI(), InteliteLastCommunication()])


class InteliteDiagnosticSensor(SensorEntity):
    """Base class that refreshes when Bluetooth diagnostics change."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self):
        self._diagnostics = None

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

    def _handle_update(self):
        """Publish the latest diagnostic value from any callback thread."""
        self.hass.add_job(self.async_write_ha_state)


class InteliteRSSI(InteliteDiagnosticSensor):
    """Expose the last Bluetooth signal strength."""

    _attr_translation_key = "bluetooth_signal"
    _attr_unique_id = "dk_zd_04_rssi"
    _attr_icon = "mdi:signal"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "dBm"

    @property
    def native_value(self):
        """Return the latest RSSI in dBm."""
        return self._diagnostics.rssi if self._diagnostics else None


class InteliteLastCommunication(InteliteDiagnosticSensor):
    """Expose the timestamp of the last successful GATT operation."""

    _attr_translation_key = "last_communication"
    _attr_unique_id = "dk_zd_04_last_communication"
    _attr_icon = "mdi:bluetooth-connect"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    # Poll the in-memory diagnostic timestamp as a fallback to dispatcher updates.
    # This does not perform Bluetooth I/O; it only refreshes the entity state.
    _attr_should_poll = True

    @property
    def native_value(self):
        """Return the last successful communication as a datetime."""
        if not self._diagnostics or not self._diagnostics.last_success:
            return None
        return datetime.fromisoformat(self._diagnostics.last_success)
