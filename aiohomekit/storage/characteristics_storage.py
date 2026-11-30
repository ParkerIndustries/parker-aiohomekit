from typing import Any

from aiohomekit.model.accessories import AccessoriesState
from aiohomekit.model.typed_dicts import HKDeviceID
from aiohomekit.storage.storage import DictStorageProtocol
from aiohomekit.utils import deserialize_broadcast_key, serialize_broadcast_key

from .storage import DictStorageFile, DictStorageMemory


class CharacteristicsStorageProtocol(DictStorageProtocol[HKDeviceID, AccessoriesState]): ...


class CharacteristicsStorageMemory(DictStorageMemory[HKDeviceID, AccessoriesState], CharacteristicsStorageProtocol): ...


class CharacteristicsStorageFile(DictStorageFile[HKDeviceID, AccessoriesState], CharacteristicsStorageProtocol):
    # AccessoriesState holds Accessories objects and a bytes key, which JSON can't carry as they are
    def _encode(self, item: AccessoriesState) -> dict[str, Any]:
        return item.as_dict() | {"broadcast_key": serialize_broadcast_key(item.broadcast_key)}

    def _decode(self, raw: dict[str, Any]) -> AccessoriesState:
        return AccessoriesState.from_dict(raw | {"broadcast_key": deserialize_broadcast_key(raw.get("broadcast_key"))})
