#
# Copyright 2021 aiohomekit team
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
from __future__ import annotations

import json
from typing import Any

import commentjson
from lark.exceptions import LarkError

JSON_ENCODE_EXCEPTIONS = (TypeError, ValueError)
JSON_DECODE_EXCEPTIONS = (json.JSONDecodeError, ValueError)


def loads(s: str | bytes | bytearray | memoryview) -> Any:
    """Load json or fallback to commentjson.

    We try to load the json with built-in json, and
    if it fails with JSONDecodeError we fallback to
    the slower but more tolerant commentjson to
    accomodate devices that use trailing commas
    in their json since iOS allows it.

    This approach ensures only devices that produce
    the technically invalid json have to pay the
    price of the double decode attempt.
    """
    try:
        return json.loads(s)
    except (json.JSONDecodeError, UnicodeDecodeError):
        try:
            return commentjson.loads(s)
        except LarkError as ex:
            raise ValueError(f"Failed to parse JSON: {ex}") from ex


def dumps(data: Any) -> str:
    """Compact JSON encoder."""
    return dump_bytes(data).decode("utf-8")


def dump_bytes(data: Any) -> bytes:
    """JSON encoder that works with iOS.

    An iPhone sends JSON like this:

    {"characteristics":[{"iid":15,"aid":2,"ev":true}]}

    Some devices (Tado Internet Bridge) depend on this some of the time.

    Compact separators and raw UTF-8 keep the output identical to the
    previous orjson-based encoder.
    """
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def dumps_indented(data: Any) -> str:
    """JSON encoder with a two-space indent."""
    return json.dumps(data, indent=2, ensure_ascii=False)
