# SPDX-License-Identifier: MPL-2.0
"""Binary primitives and the supported asset profile. No game content."""

import hashlib
import struct

BUILD = 27243501
PLAYER_PACKAGE = "18235e0c9ec0e636"
BOOT_PACKAGE = "9ba626afa44a3aa3"
STEM = f"Addon/{BOOT_PACKAGE}.patch_0"
ANIM = 0x931E336D7646CC26
MACHINE = 0x4D1C334D294DFA97, 0xA486D4045106165C
ENTER = 0x070B422612518DEB, ANIM
EXIT = 0x39250E5B6313A0B2, ANIM
HOLD = 0xE32B270524630569, ANIM
BANK = 0xB24140866A2FB24B, 0x535A7BD3E650D799
DEPENDENCY = BANK[0], 0xAF32095C82F2B070
PLAY_CUE = 0x6C943473
STOP_CUE = 0x47E68A70
RATE = 48000
MIB = 1024 * 1024
Key = tuple[int, int]


class Invalid(ValueError):
    """An input cannot safely be used with this profile."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, offset=0):
    return struct.unpack_from("<I", data, offset)[0]


def u64(data, offset=0):
    return struct.unpack_from("<Q", data, offset)[0]


def le32(value):
    return struct.pack("<I", value)


def align16(buf):
    buf.extend(bytes(-len(buf) % 16))


def resource_name(key: Key):
    return f"{key[0]:016x}.{key[1]:016x}"
