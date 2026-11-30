from pathlib import Path

from aiohomekit.model.accessories import Accessories, AccessoriesState
from aiohomekit.storage.characteristics_storage import CharacteristicsStorageFile

FIXTURE = Path(__file__).parent / "fixtures" / "koogeek_ls1.json"


async def test_characteristics_file_round_trips(tmp_path: Path):
    location = tmp_path / "characteristics.json"
    state = AccessoriesState(
        Accessories.from_file(FIXTURE), config_num=3, broadcast_key=bytes.fromhex("0a0b0c"), state_num=7
    )

    await CharacteristicsStorageFile(location).save("00:00:01:00:00:02", state)

    loaded = await CharacteristicsStorageFile(location).get("00:00:01:00:00:02")
    assert loaded is not None
    assert loaded.as_dict() == state.as_dict()
    assert loaded.broadcast_key == bytes.fromhex("0a0b0c")
