# SPDX-License-Identifier: MPL-2.0
"""Content signatures, not the Steam build number alone, gate binary edits."""

from pathlib import Path

from .common import (
    BANK,
    BUILD,
    DEPENDENCY,
    ENTER,
    EXIT,
    HOLD,
    MACHINE,
    PLAYER_PACKAGE,
    require,
    resource_name,
    sha,
)
from .stock import Stock

STOCK_DIGESTS = {
    BANK: "58ec1d9b5344841bd498d6f64c3cd08ad5f198d559ae9d71fe0958295d161bd7",
    DEPENDENCY: "f74488c49fe66ab63f837c56cc680f05b70b9722a8bd5073c9003acf2b08e96c",
    MACHINE: "727e2ae8356f9b9c7813df4872a87952bab8d5b2cd9fce56e523e1a19e2e2f01",
    ENTER: "b8cb4c89fe39a8a0fc6334ca118459300baffcebb9904faab2c104f0a2e8ccf5",
    EXIT: "19540e7e3cddecf4be01bb45de35b83a571b7d3623e3e1344e52126ed0851e57",
    HOLD: "4474a578aaef9fb0a11409bbce90a707769cc2aa722c106c7f0348ce100f59cd",
}


def check_stock(key, data):
    require(
        sha(data) == STOCK_DIGESTS[key],
        f"Stock {resource_name(key)} differs from the Build {BUILD} profile. "
        "Check the game installation or use a profile for the updated assets.",
    )


def load_stock(game: Path):
    root = game / "data" if (game / "data").is_dir() else game
    require(
        (root / "bundles.nxa").is_file(),
        "Point --game at the Helldivers 2 installation or its data directory (bundles.nxa).",
    )
    with Stock(root) as reader:
        rows = reader.select(PLAYER_PACKAGE, STOCK_DIGESTS)
    for key, blob in rows.items():
        check_stock(key, blob)
    return rows
