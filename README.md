# Intelite for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Open Intelite in Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Jeremesk&repository=intelite-home-assistant&category=integration)

This button opens the repository in the Home Assistant Marketplace or HACS. The repository must be public on GitHub.
<!-- ha-marketplace:exclude-end -->

Custom Bluetooth integration for the Intelite **DK-ZD-04(High)** light string controller. It provides an effect selector, reads back the mode reported by the controller, and exposes Bluetooth diagnostics.

## Features

- The `select.intelite_mode` entity provides eight effects: Combination, Waves, Sequential, SloGo, Sequential flashing, Fade, Continuous flashing, and Automatic solid colors.
- After a successful GATT write, the selector immediately displays the acknowledged command with the `assumed_state` attribute. A readback is performed after 2 seconds; the controller's reported value replaces the command, even when it differs.
- The current mode is also read at startup and every 60 seconds. If the read fails or the received frame is unknown, the state becomes unknown.
- The displayed mode is decoded from the Bluetooth characteristic. The controller does not provide independent confirmation of the visual effect.
- Available actions: `intelite.set_mode`, `intelite.set_waves`, and `intelite.get_mode`. The `intelite_available` event signals that the controller has returned.
- Three diagnostic entities expose the controller state: `binary_sensor.intelite_controller_detected` (a GATT exchange succeeded in the last two minutes; reachability is checked every 30 seconds), `sensor.intelite_bluetooth_signal` (dBm), and `sensor.intelite_last_communication` (timestamp).
- If the command characteristic is missing after reconnecting, the integration clears the GATT cache and retries once without the cached services. On Home Assistant 2026.6 or newer it also requests an active scan; older versions rely on advertisements from their configured scanners.
- The `intelite.diagnose` service provides detailed information, including the last successful GATT operation and the most recent error. Diagnostic history is kept in memory until Home Assistant restarts or the integration is reloaded.

Existing installations keep their registered entity IDs. The names shown in Home Assistant are translated according to the selected language.

## Installation and automatic discovery

1. Make sure Home Assistant Bluetooth has an adapter or proxy that can connect to the light string.
2. Install the integration through HACS, or copy `custom_components/intelite` into your Home Assistant `custom_components` directory.
3. Restart Home Assistant and power on the light string. Close the Intelite mobile app if it is holding the Bluetooth connection.
4. Go to **Settings → Devices & services**, open the **Intelite** discovery notification, select **Configure**, and confirm. You can also use **Add integration → Intelite** to select a discovered controller.
5. Add the **Effect mode** entity to your dashboard. The three diagnostic entities are available under the same integration device.

The integration looks for the advertised Bluetooth service `00001000-0000-1000-8000-00805f9b34fb` and verifies the `DK-ZD-04(High)` model over a Bluetooth connection. The controller address is saved during setup. One controller per integration instance is supported. Discovery depends on Bluetooth range and the controller's advertisements.

### YAML configuration and migration

The existing YAML configuration remains supported. To migrate to the UI, remove the `intelite:` block from `configuration.yaml`, restart Home Assistant, then follow the setup steps above. Create a backup before migrating.

Manual configuration is also supported:

~~~yaml
intelite:
  address: "AA:BB:CC:DD:EE:FF"
~~~

Replace the example address with the controller's Bluetooth address. To find it, open **Settings → Devices & services → Bluetooth → Configure**, then use the **Bluetooth Advertisement Monitor**. Compare advertisements while turning the controller off and on. Do not publish the real address. See the [Home Assistant Bluetooth documentation](https://www.home-assistant.io/connectivity/bluetooth/).

## Automation on power-up

The example in `examples/automation.yaml` applies Waves when a smart plug turns on and when Bluetooth becomes available again. Replace `switch.your_wemo` with your plug entity. The delay gives the controller time to start.

## Observed protocol

The controller advertises the service `00001000-0000-1000-8000-00805f9b34fb`. Characteristic `1001` is read and written with response. Observed frames are 20 bytes long and start with `54 50`.

For the seven animated effects, bytes at indices 2, 3, and 4 satisfy `byte[2] XOR byte[3] = F9` and `byte[2] XOR byte[4] = 55`. XOR of bytes 2 and 5 identifies the mode in the captures studied.

| Hex code | Effect |
| --- | --- |
| 50 | SloGo |
| 51 | Sequential flashing |
| 52 | Fade |
| 53 | Continuous flashing |
| 55 | Combination |
| 56 | Waves |
| 57 | Sequential |

Automatic solid colors uses a distinct signature, validated separately in `protocol.py`. Indices are zero-based. For example, Waves produced `6C XOR 3A = 56` from Home Assistant and `2A XOR 7C = 56` from the iPhone. Fade produced `6C XOR 3E = 52` from the iPhone.

These signatures were inferred from tests on one controller. Colors may affect other bytes. This is not an official protocol specification, and other hardware versions may differ. The write frames are captures used during visual testing.

## Tests

The protocol, diagnostics, selector, and GATT recovery tests use simulated Bluetooth/Home Assistant interfaces and do not require Home Assistant or a physical controller.

~~~sh
python3 -m unittest discover -s tests
~~~

Hardware testing is still required to validate the controller model and Bluetooth range. Close the Intelite mobile app if it is holding the connection. If the mode remains unknown, check power, Bluetooth range, and the controller model.

## Privacy

The local configuration contains the Bluetooth address. Do not commit it to your Home Assistant configuration repository, backups, or secrets.
