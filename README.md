# Govee H5086 Live Power

Reads live power from a Govee H5086 plug over Bluetooth, for Home Assistant.
It keeps one connection open and takes a reading about every 2 seconds, so it
can catch short loads such as a pet feeder motor.

**Read-only.** It has no code to switch the plug or change its settings.

## Needs
A Bluetooth receiver near the plug that can make connections, such as an
ESPHome proxy with `bluetooth_proxy: active: true`. Shelly relays only listen.
It uses one of the proxy's connection slots full time, and no other
integration should connect to the same plug.

## Install
Add this repository to HACS as an Integration, install it, restart if asked,
then Settings > Devices & services > Add integration > Govee H5086 Live Power.

## Entities
Power, Current, Voltage, Energy today, Running, and Bluetooth status.
"Running" turns on at 3 W or more; change that under the gear (Configure).
Bluetooth status says why there are no readings when something is wrong.

## Credits
Protocol work by [dkt01/govee-local-api](https://github.com/dkt01/govee-local-api)
(BSD-3-Clause; its license is in `LICENSE`) and the projects it credits.
