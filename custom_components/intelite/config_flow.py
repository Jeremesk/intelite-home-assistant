"""Discover and configure Intelite Bluetooth controllers."""
import asyncio
import logging

from bleak import BleakClient
from bleak_retry_connector import establish_connection
import voluptuous as vol

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow
from homeassistant.core import callback

from . import DOMAIN, MODEL, MODEL_UUID, SERVICE_UUID

_LOGGER = logging.getLogger(__name__)


class CannotConnect(Exception):
    """The controller could not be reached."""


class WrongModel(Exception):
    """The discovered controller is not the supported model."""


async def async_validate(hass, address):
    """Verify the model over GATT before offering configuration."""
    device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if device is None:
        raise CannotConnect
    try:
        async with asyncio.timeout(30):
            client = await establish_connection(BleakClient, device, device.name or address)
            try:
                characteristic = client.services.get_characteristic(MODEL_UUID)
                if characteristic is None:
                    raise WrongModel
                model = (await client.read_gatt_char(characteristic)).decode(
                    "utf-8", errors="replace"
                ).strip()
                if model != MODEL:
                    raise WrongModel
            finally:
                if client.is_connected:
                    try:
                        await client.disconnect()
                    except Exception:
                        # A disconnect failure must not invalidate a successful model check.
                        _LOGGER.debug(
                            "Déconnexion Bluetooth Intelite incomplète pendant la configuration",
                            exc_info=True,
                        )
    except WrongModel:
        raise
    except Exception as err:
        _LOGGER.debug("Connexion Intelite impossible", exc_info=True)
        raise CannotConnect from err


class InteliteConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure one Intelite controller."""

    VERSION = 1

    def __init__(self):
        self._address = None

    @callback
    def _already_configured(self):
        """Prevent duplicate controllers, including legacy YAML setups."""
        return bool(self._async_current_entries() or DOMAIN in self.hass.data)

    async def async_step_bluetooth(self, discovery_info):
        """Handle a Bluetooth advertisement matching the service UUID."""
        if self._already_configured():
            return self.async_abort(reason="already_configured")
        self._address = discovery_info.address.upper()
        await self.async_set_unique_id(self._address)
        self._abort_if_unique_id_configured()
        try:
            await async_validate(self.hass, self._address)
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        except WrongModel:
            return self.async_abort(reason="wrong_model")
        self.context["title_placeholders"] = {"name": "Intelite"}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(self, user_input=None):
        """Confirm the discovered controller."""
        if self._already_configured():
            return self.async_abort(reason="already_configured")
        if user_input is not None:
            try:
                await async_validate(self.hass, self._address)
            except CannotConnect:
                return self.async_show_form(
                    step_id="bluetooth_confirm", errors={"base": "cannot_connect"},
                    description_placeholders={"address": self._address},
                )
            except WrongModel:
                return self.async_abort(reason="wrong_model")
            return self.async_create_entry(
                title="Intelite", data={"address": self._address}
            )
        return self.async_show_form(
            step_id="bluetooth_confirm", description_placeholders={"address": self._address}
        )

    async def async_step_user(self, user_input=None):
        """Offer a manual selection of discovered candidates."""
        if self._already_configured():
            return self.async_abort(reason="already_configured")
        devices = {
            item.address.upper(): f"{item.name or 'Intelite'} ({item.address})"
            for item in bluetooth.async_discovered_service_info(self.hass, connectable=True)
            if SERVICE_UUID in {uuid.lower() for uuid in item.service_uuids}
        }
        if not devices:
            return self.async_abort(reason="no_devices_found")
        errors = {}
        if user_input is not None:
            address = user_input["address"]
            try:
                await async_validate(self.hass, address)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except WrongModel:
                errors["base"] = "wrong_model"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Intelite", data={"address": address})
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required("address"): vol.In(devices)}),
            errors=errors,
        )
