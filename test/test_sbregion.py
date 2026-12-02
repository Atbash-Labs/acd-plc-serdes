import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

from acd.record.sbregion import SbRegionRecord


def _fake_dat_record(identifier=64250):
    return SimpleNamespace(
        identifier=identifier,
        record=SimpleNamespace(record_buffer=b""),
    )


def _fake_parsed_region(language_type: str, payload: bytes, region_id: int = 42):
    return SimpleNamespace(
        header=SimpleNamespace(language_type=language_type, identifier=region_id),
        record_buffer=payload,
    )


def test_parse_decodes_valid_utf16_and_resolves_tags():
    payload = "XIC(@000A@)OTE(@000B@);".encode("utf-16-le") + b"\x00\x00"
    fake_region = _fake_parsed_region("Rung NT", payload, region_id=101)

    with patch(
        "acd.record.sbregion.FafaSbregions.from_bytes", return_value=fake_region
    ):
        result = SbRegionRecord.parse(
            _fake_dat_record(), {0xA: "StartPB", 0xB: "MotorRun"}
        )

    assert result == (101, "XIC(StartPB)OTE(MotorRun);", "")


def test_parse_skips_encrypted_non_utf16_sbregion():
    # Unpaired UTF-16-LE surrogate bytes (0x00 0xD8) mimic encrypted source-protected payloads.
    encrypted_payload = b"\x00\xd8\xff\xff\x12\x34"
    for lang in ("Rung NT", "REGION NT"):
        fake_region = _fake_parsed_region(lang, encrypted_payload, region_id=202)
        with patch(
            "acd.record.sbregion.FafaSbregions.from_bytes", return_value=fake_region
        ):
            assert SbRegionRecord.parse(_fake_dat_record(), {}) is None


def test_post_init_skips_encrypted_non_utf16_sbregion():
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE rungs(object_id int, rung text, seq_number int)")

    encrypted_payload = b"\x00\xd8\xff\xff\x12\x34"
    fake_region = _fake_parsed_region("Rung NT", encrypted_payload, region_id=303)

    with patch(
        "acd.record.sbregion.FafaSbregions.from_bytes", return_value=fake_region
    ):
        SbRegionRecord(cur, _fake_dat_record())

    assert cur.execute("SELECT count(*) FROM rungs").fetchone()[0] == 0
    conn.close()
