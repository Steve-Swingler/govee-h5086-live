"""Keeps one Bluetooth session open to a plug and reads its power."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import logging
import time

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback

from . import protocol
from .const import (
    BACKOFF_MAX,
    BACKOFF_MIN,
    HANDSHAKE_TIMEOUT,
    STALE_AFTER,
    STATUS_CONNECTED,
    STATUS_CONNECTING,
    STATUS_ERROR,
    STATUS_HANDSHAKE,
    STATUS_NO_DATA,
    STATUS_NO_HANDSHAKE,
    STATUS_NOT_SEEN,
    STATUS_STARTING,
    UNAVAILABLE_AFTER,
)

_LOGGER = logging.getLogger(__name__)


class SessionError(Exception):
    """The session ended; carries the status to show."""

    def __init__(self, status: str, message: str) -> None:
        super().__init__(message)
        self.status = status


class PlugClient:
    """Owns the connection loop for one plug."""

    def __init__(
        self, hass: HomeAssistant, address: str, name: str, interval: float
    ) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self.interval = interval
        self.reading: protocol.PowerReading | None = None
        self.status = STATUS_STARTING
        self._reading_at = 0.0
        self._listeners: list[Callable[[], None]] = []
        self._task: asyncio.Task[None] | None = None
        self._last_error: str | None = None
        self._clear_cache = False

    @property
    def available(self) -> bool:
        return (
            self.reading is not None
            and time.monotonic() - self._reading_at < UNAVAILABLE_AFTER
        )

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def _set_status(self, status: str) -> None:
        if status != self.status:
            self.status = status
        self._notify()

    def start(self) -> None:
        self._task = self.hass.async_create_background_task(
            self._run(), f"govee_h5086_live {self.address}"
        )

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _run(self) -> None:
        backoff = BACKOFF_MIN
        while True:
            before = self._reading_at
            try:
                await self._session()
            except SessionError as err:
                self._report(err.status, str(err))
            except Exception as err:  # noqa: BLE001 - keep retrying whatever happens
                self._report(STATUS_ERROR, f"{type(err).__name__}: {err}")
            if self._reading_at != before:
                backoff = BACKOFF_MIN
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, BACKOFF_MAX)

    def _report(self, status: str, message: str) -> None:
        """Log each new problem once as a warning, and repeats as debug."""
        level = logging.DEBUG if message == self._last_error else logging.WARNING
        _LOGGER.log(level, "%s (%s): %s", self.name, self.address, message)
        self._last_error = message
        self._set_status(status)

    async def _session(self) -> None:
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise SessionError(
                STATUS_NOT_SEEN, "no connectable Bluetooth receiver can hear the plug"
            )

        self._set_status(STATUS_CONNECTING)
        lost = asyncio.Event()
        frames: asyncio.Queue[bytes] = asyncio.Queue()
        client = await establish_connection(
            BleakClientWithServiceCache,
            device,
            self.name,
            disconnected_callback=lambda _client: lost.set(),
            max_attempts=3,
        )
        try:
            if self._clear_cache:
                # A stale service list makes the plug look silent. Clear it, then
                # reconnect on the next pass so the services are read afresh.
                self._clear_cache = False
                await client.clear_cache()
                raise SessionError(
                    STATUS_NO_HANDSHAKE, "cleared cached Bluetooth services"
                )
            await client.start_notify(
                protocol.NOTIFY_CHAR,
                lambda _char, data: frames.put_nowait(bytes(data)),
            )
            self._set_status(STATUS_HANDSHAKE)
            key = await self._handshake(client, frames)
            await self._read_loop(client, frames, lost, key)
        finally:
            with contextlib.suppress(Exception):
                await client.disconnect()

    async def _handshake(self, client, frames: asyncio.Queue[bytes]) -> bytes:
        await client.write_gatt_char(
            protocol.WRITE_CHAR, protocol.hello(), response=False
        )
        seen: list[str] = []
        try:
            async with asyncio.timeout(HANDSHAKE_TIMEOUT):
                while True:
                    raw = await frames.get()
                    if (key := protocol.session_key(raw)) is not None:
                        break
                    seen.append(raw.hex())
        except TimeoutError:
            self._clear_cache = True
            raise SessionError(
                STATUS_NO_HANDSHAKE,
                "connected, but the plug did not answer the handshake "
                f"(other frames received: {len(seen)})",
            ) from None
        await client.write_gatt_char(
            protocol.WRITE_CHAR, protocol.confirm(), response=False
        )
        await asyncio.sleep(0.15)
        return key

    async def _read_loop(
        self, client, frames: asyncio.Queue[bytes], lost: asyncio.Event, key: bytes
    ) -> None:
        loop = asyncio.get_running_loop()
        last_good = loop.time()
        while not lost.is_set():
            # Asking for power also keeps the link alive.
            await client.write_gatt_char(
                protocol.WRITE_CHAR, protocol.power_query(key), response=False
            )
            next_poll = loop.time() + self.interval
            while (wait := next_poll - loop.time()) > 0:
                try:
                    raw = await asyncio.wait_for(frames.get(), wait)
                except TimeoutError:
                    break
                if (reading := protocol.parse_power(raw, key)) is None:
                    continue
                last_good = loop.time()
                self.reading = reading
                self._reading_at = time.monotonic()
                if self.status != STATUS_CONNECTED:
                    _LOGGER.info("%s: receiving power readings", self.name)
                    self._last_error = None
                self._set_status(STATUS_CONNECTED)
            if loop.time() - last_good > STALE_AFTER:
                raise SessionError(
                    STATUS_NO_DATA, "session is open but no power readings arrive"
                )
        raise SessionError(STATUS_CONNECTING, "the plug dropped the connection")
