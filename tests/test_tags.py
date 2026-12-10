"""Tests for the tags (decoding of the values of the heat pump)."""
import pytest

from custom_components.waterkotte_heatpump.pywaterkotte_ha.const import TRANSLATIONS
from custom_components.waterkotte_heatpump.pywaterkotte_ha.error import InvalidValueException
from custom_components.waterkotte_heatpump.pywaterkotte_ha.tags import WKHPTag

LANG_MAP = TRANSLATIONS["en"]


def test_decode_alarms() -> None:
    """Test that the alarm bits (provided as strings by the heat pump) are decoded with the labels of the bits."""
    tag = WKHPTag.ALARM_BITS
    values = ["0"] * len(tag.tags)
    # I52: bit 0 and bit 15 (bit 13 & 14 are no alarms)
    values[0] = str((1 << 0) | (1 << 13) | (1 << 14) | (1 << 15))
    # I2608: bit 2 (as float string)
    values[1] = "4.0"

    assert tag.decode_f(tag, values, LANG_MAP) == ", ".join([
        LANG_MAP["I52"][0], LANG_MAP["I52"][15], LANG_MAP["I2608"][2],
    ])


def test_decode_no_alarms() -> None:
    tag = WKHPTag.ALARM_BITS
    assert tag.decode_f(tag, ["0"] * len(tag.tags), LANG_MAP) == ""
    assert tag.decode_f(tag, [None] * len(tag.tags), LANG_MAP) == ""


def test_decode_alarms_skips_invalid_values() -> None:
    """Test that values which are no numbers (e.g. 'E') don't break the decoding of the other alarms."""
    tag = WKHPTag.ALARM_BITS
    values = ["0"] * len(tag.tags)
    values[0] = "E"
    values[1] = "4"
    values[2] = "n/a"
    assert tag.decode_f(tag, values, LANG_MAP) == LANG_MAP["I2608"][2]


def test_monthly_tags_are_unique() -> None:
    """Test that each month has its own tag (an alias would report the value of another month)."""
    for prefix in ("ENG_HEATPUMP_COP_MONTH", "ENG_CONSUMPTION_COMPRESSOR", "ENG_CONSUMPTION_SOURCEPUMP",
                   "ENG_CONSUMPTION_EXTERNALHEATER", "ENG_CONSUMPTION_TOTAL", "ENG_PRODUCTION_HEATING",
                   "ENG_PRODUCTION_TOTAL", "ENG_PRODUCTION_WARMWATER",
                   "ENG_PRODUCTION_POOL"):
        tags = [WKHPTag[f"{prefix}{month:02d}"] for month in range(1, 13)]
        assert len({tag.tags[0] for tag in tags}) == 12, prefix
        # the 12 months are consecutive tags (or pairs of tags)
        numbers = [int(name[1:]) for tag in tags for name in tag.tags]
        assert numbers == list(range(numbers[0], numbers[0] + len(numbers))), prefix
        assert all(tag.name == f"{prefix}{month:02d}" for month, tag in zip(range(1, 13), tags, strict=True)), prefix


@pytest.mark.parametrize(
    ("tag", "raw", "expected"),
    [
        # the raw values of the heat pump are strings
        (WKHPTag.INFO_SERIES, ["2"], "Ai1+"),
        (WKHPTag.INFO_SERIES, ["999"], "UNKNOWN_SERIES_999"),
        (WKHPTag.INFO_SERIES, [""], None),
        (WKHPTag.INFO_ID, ["0"], "Ai1 5005.4"),
        (WKHPTag.ENABLE_HEATING, ["2"], "manual"),
        (WKHPTag.ENABLE_HEATING, ["7"], "Error"),
        (WKHPTag.TEMPERATURE_POOL_MODE, ["3"], "mode3"),
        # the value after the last mode (an IndexError/KeyError before)
        (WKHPTag.TEMPERATURE_POOL_MODE, ["4"], "Error"),
        (WKHPTag.TEMPERATURE_HEATING_MODE, ["5.0"], "mode5"),
        (WKHPTag.TEMPERATURE_HEATING_MODE, [None], None),
        (WKHPTag.STATUS_HEATING, ["1"], "on"),
        (WKHPTag.COP_HEATPUMP_ACTUAL_YEAR_INFO, ["26"], 2026),
        (WKHPTag.COP_HEATPUMP_ACTUAL_YEAR_INFO, [None], None),
        (WKHPTag.VERSION_BIOS, ["405"], "4.05"),
        (WKHPTag.INFO_SERIAL, ["1015", "123456"], "WE15123456"),
        (WKHPTag.INFO_SERIAL, ["1015", None], None),
        # the adjustments of the temperatures: the raw value is the index of the adjustment (-2..2 K)
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, ["0"], -2.0),
        (WKHPTag.TEMPERATURE_MIX1_ADJUST, ["4"], 0.0),
        (WKHPTag.TEMPERATURE_POOL_ADJUST, ["7"], 1.5),
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, ["9"], None),
    ],
)
def test_decode(tag: WKHPTag, raw: list, expected) -> None:
    assert tag.decode_f(tag, raw) == expected


@pytest.mark.parametrize(
    ("tag", "value", "expected"),
    [
        (WKHPTag.ENABLE_HEATING, "auto", {"I30": "1"}),
        (WKHPTag.TEMPERATURE_POOL_MODE, "mode2", {"I527": "2"}),
        (WKHPTag.HOLIDAY_ENABLED, True, {"D420": "1"}),
        (WKHPTag.TEMPERATURE_HEATING_SETPOINT_FOR_SOLAR, 21.5, {"A1710": "215"}),
        (WKHPTag.TEMPERATURE_HEATING_SETPOINT_FOR_SOLAR, 21, {"A1710": "210"}),
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, -1.5, {"I263": "1"}),
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, 2, {"I263": "8"}),
        # the value of a number entity (float) for an integer tag
        (WKHPTag.PUMPSERVICE_SOURCEPUMP_PRE_RUNTIME_I1278, 30.0, {"I1278": "30"}),
    ],
)
def test_encode(tag: WKHPTag, value, expected: dict) -> None:
    encoded = {}
    tag.encode_f(tag, value, encoded)
    assert encoded == expected


@pytest.mark.parametrize(
    ("tag", "value"),
    [
        (WKHPTag.ENABLE_HEATING, "unknown_state"),
        (WKHPTag.TEMPERATURE_POOL_MODE, "mode9"),
        (WKHPTag.HOLIDAY_ENABLED, "1"),
        (WKHPTag.TEMPERATURE_HEATING_SETPOINT_FOR_SOLAR, "21.5"),
        (WKHPTag.HOLIDAY_START_TIME, "2026-12-20"),
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, 0.25),
        (WKHPTag.TEMPERATURE_HEATING_ADJUST, 2.5),
    ],
)
def test_encode_invalid_value(tag: WKHPTag, value) -> None:
    """Test that an invalid value is raised (instead of an assert or of writing nothing)."""
    with pytest.raises(InvalidValueException):
        tag.encode_f(tag, value, {})


@pytest.mark.parametrize(
    ("tag", "raw", "expected"),
    [
        # the monthly values of a heat pump: the low word and the high word (the web interface shows the same values)
        (WKHPTag.ENG_PRODUCTION_HEATING01, ["11216", "17821"], 5029.5),
        (WKHPTag.ENG_PRODUCTION_HEATING04, ["19472", "17697"], 2580.8),
        (WKHPTag.ENG_PRODUCTION_WARMWATER01, ["18368", "17271"], 247.3),
        (WKHPTag.ENG_CONSUMPTION_TOTAL04, ["23136", "17451"], 685.4),
        (WKHPTag.ENG_PRODUCTION_POOL01, ["0", "0"], 0.0),
        (WKHPTag.ENG_PRODUCTION_HEATING01, ["11216", None], None),
    ],
)
def test_decode_monthly_float_words(tag: WKHPTag, raw: list, expected) -> None:
    """Test that the monthly values above 3276.7 kWh are decoded (32-bit floats in pairs of 16-bit tags)."""
    assert tag.decode_f(tag, raw) == expected
