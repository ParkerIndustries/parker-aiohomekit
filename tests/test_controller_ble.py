from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
import pytest

from aiohomekit.controller.ble.controller import BleController
from aiohomekit.exceptions import AccessoryNotFoundError
from aiohomekit.storage.characteristics_storage import CharacteristicsStorageMemory
from aiohomekit.storage.pairing_data_storage import PairingDataStorageMemory

ADVERTISEMENT_DATA_DEFAULTS = {
    "local_name": "",
    "manufacturer_data": {},
    "service_data": {},
    "service_uuids": [],
    "rssi": -127,
    "platform_data": ((),),
    "tx_power": -127,
}

BLE_DEVICE_DEFAULTS = {
    "name": None,
    "rssi": -127,
    "details": None,
}


def generate_advertisement_data(**kwargs: Any) -> AdvertisementData:
    """Generate advertisement data with defaults."""
    new = kwargs.copy()
    for key, value in ADVERTISEMENT_DATA_DEFAULTS.items():
        new.setdefault(key, value)
    return AdvertisementData(**new)


def generate_ble_device(
    address: str | None = None,
    name: str | None = None,
    details: Any | None = None,
    rssi: int | None = None,
    **kwargs: Any,
) -> BLEDevice:
    """Generate a BLEDevice with defaults."""
    new = kwargs.copy()
    if address is not None:
        new["address"] = address
    if name is not None:
        new["name"] = name
    if details is not None:
        new["details"] = details
    if rssi is not None:
        new["rssi"] = rssi
    for key, value in BLE_DEVICE_DEFAULTS.items():
        new.setdefault(key, value)
    return BLEDevice(**new)


@pytest.fixture
def mock_bleak_scanner() -> MagicMock:
    return MagicMock()


@pytest.fixture
def ble_controller(mock_bleak_scanner: MagicMock) -> BleController:
    controller = BleController(CharacteristicsStorageMemory(), PairingDataStorageMemory(), mock_bleak_scanner)
    return controller


def test_discovery_with_none_name(mock_bleak_scanner: MagicMock, ble_controller: BleController):
    ble_device_with_short_name = generate_ble_device(name="Nam", address="00:00:00:00:00:00")
    ble_device_with_name = generate_ble_device(name="Name in Full", address="00:00:00:00:00:00")
    ble_device = generate_ble_device(
        name=None,
        address="00:00:00:00:00:00",
    )
    adv = generate_advertisement_data(
        local_name=None,
        manufacturer_data={76: b"\x061\x00\x80\xe7\x14j74\x06\x00\x9f!\x04\x02<\xb9\xeb\x0e"},
    )
    ble_controller._device_detected(ble_device, adv)
    assert "80:e7:14:6a:37:34" in ble_controller._discoveries
    ble_controller._device_detected(ble_device_with_short_name, adv)
    assert "80:e7:14:6a:37:34" in ble_controller._discoveries
    assert ble_controller._discoveries["80:e7:14:6a:37:34"].name == "Nam (00:00:00:00:00:00)"
    ble_controller._device_detected(ble_device, adv)
    assert ble_controller._discoveries["80:e7:14:6a:37:34"].name == "Nam (00:00:00:00:00:00)"
    ble_controller._device_detected(ble_device_with_name, adv)
    assert ble_controller._discoveries["80:e7:14:6a:37:34"].name == "Name in Full (00:00:00:00:00:00)"
    ble_controller._device_detected(ble_device_with_short_name, adv)
    assert ble_controller._discoveries["80:e7:14:6a:37:34"].name == "Name in Full (00:00:00:00:00:00)"


class Bleak1Scanner:
    """A BleakScanner as bleak 1+ has it: the detection callback is a constructor argument only."""

    def __init__(self, detection_callback=None):
        self.detection_callback = detection_callback
        self.is_running = False

    async def start(self):
        self.is_running = True

    async def stop(self):
        self.is_running = False


async def test_its_own_scanner_gets_the_callback_at_construction(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("aiohomekit.controller.ble.controller.BleakScanner", Bleak1Scanner)
    controller = BleController(CharacteristicsStorageMemory(), PairingDataStorageMemory())

    await controller.start()
    scanner = controller._scanner
    assert isinstance(scanner, Bleak1Scanner)
    assert scanner.is_running and scanner.detection_callback == controller._device_detected

    await controller.stop()
    assert not scanner.is_running


async def test_a_given_bleak1_scanner_starts_without_a_callback():
    scanner = Bleak1Scanner()
    controller = BleController(CharacteristicsStorageMemory(), PairingDataStorageMemory(), scanner)

    await controller.start()
    assert scanner.is_running

    await controller.stop()
    assert not scanner.is_running


async def test_start_loads_pairings_from_storage_and_stop_shuts_them_down():
    pairing_data_storage = PairingDataStorageMemory()
    controller = BleController(CharacteristicsStorageMemory(), pairing_data_storage, Bleak1Scanner())
    pairing = MagicMock(shutdown=AsyncMock())
    controller.load_pairings_from_storage = AsyncMock()  # type: ignore[method-assign]
    controller._pairings["00:00:01:00:00:02"] = pairing

    await controller.start()
    controller.load_pairings_from_storage.assert_awaited_once()

    await controller.stop()
    pairing.shutdown.assert_awaited_once()
    assert not controller.pairings


async def test_lookups_normalise_the_device_id(ble_controller: BleController):
    ble_device = generate_ble_device(name="Name", address="00:00:00:00:00:00")
    adv = generate_advertisement_data(
        manufacturer_data={76: b"\x061\x00\x80\xe7\x14j74\x06\x00\x9f!\x04\x02<\xb9\xeb\x0e"},
    )
    ble_controller._device_detected(ble_device, adv)
    ble_controller._scanner.discovered_devices_and_advertisement_data = {"00:00:00:00:00:00": (ble_device, adv)}

    assert await ble_controller.is_reachable("80:E7:14:6A:37:34")
    assert (
        await ble_controller.find("80:E7:14:6A:37:34", timeout_sec=0.1)
        is ble_controller._discoveries["80:e7:14:6a:37:34"]
    )


async def test_find_waits_for_the_advertisement_under_the_normalised_id(ble_controller: BleController):
    ble_device = generate_ble_device(name="Name", address="00:00:00:00:00:00")
    adv = generate_advertisement_data(
        manufacturer_data={76: b"\x061\x00\x80\xe7\x14j74\x06\x00\x9f!\x04\x02<\xb9\xeb\x0e"},
    )
    finding = asyncio.create_task(ble_controller.find("80:E7:14:6A:37:34", timeout_sec=1))
    await asyncio.sleep(0)

    ble_controller._device_detected(ble_device, adv)

    assert (await finding).description.id == "80:e7:14:6a:37:34"
    assert not ble_controller._ble_futures


async def test_find_times_out_with_accessory_not_found(ble_controller: BleController):
    with pytest.raises(AccessoryNotFoundError):
        await ble_controller.find("80:E7:14:6A:37:34", timeout_sec=0.01)
