"""Validate and load the pinned ENCORE dependency matrix."""

import csv
import hashlib
import io
from collections import Counter

EXPECTED_SHA256 = "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9"
RELEASE = "September 2025"
SOURCE = "https://encorenature.org/en/data-and-methodology/methodology"
METADATA_FIELDS = (
    "ISIC Unique code",
    "ISIC Section",
    "ISIC Division",
    "ISIC Group",
    "ISIC Class",
    "ISIC level used for analysis ",
)
ORDINAL_RATINGS = ("VL", "L", "M", "H", "VH")
RATING_CATEGORIES = ORDINAL_RATINGS + ("N/A", "ND")


def load_matrix(path):
    raw = path.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    if checksum != EXPECTED_SHA256:
        raise ValueError(
            f"ENCORE checksum mismatch. Expected {EXPECTED_SHA256}, received {checksum}. "
            f"Obtain the unchanged {RELEASE} dependency ratings CSV."
        )

    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    headers = reader.fieldnames
    if not headers or tuple(headers[:len(METADATA_FIELDS)]) != METADATA_FIELDS:
        raise ValueError("Unexpected ENCORE activity metadata columns.")
    services = headers[len(METADATA_FIELDS):]
    rows = list(reader)
    if len(rows) != 271 or len(services) != 25 or len(set(services)) != len(services):
        raise ValueError("Unexpected ENCORE dimensions or repeated service headers.")
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("Malformed row or missing CSV field.")
    keys = [tuple(row[field].strip() for field in METADATA_FIELDS) for row in rows]
    if len(set(keys)) != len(rows):
        raise ValueError("Repeated complete activity metadata keys.")
    categories = Counter(row[service].strip() for row in rows for service in services)
    if categories.keys() - set(RATING_CATEGORIES):
        raise ValueError("Unrecognized materiality rating.")
    return rows, services, len(raw), checksum
