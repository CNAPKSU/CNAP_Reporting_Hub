"""Over Time tables shade each cell by the number it shows (MW 2026-11-30).

The tables print means to one decimal. Before this, the color came from the unrounded mean, so
4.27, 4.30 and 4.34 all read "4.3" but could be pale red, white and pale blue.
"""

from apps.analytics.report import _restyle, heat_div, heat_mean, shown


def _lon(values):
    return {
        "rows": [{"cells": [{"mean": v} for v in values]}],
        "overall": [{"mean": None}],
    }


def test_shown_matches_the_printed_value():
    assert shown(4.27) == 4.3
    assert shown(4.34) == 4.3
    assert shown(4.25) == 4.3  # halves round up, like floatformat
    assert shown(None) is None


def test_cells_that_read_the_same_get_the_same_color():
    lon = _lon([3.4, 3.9, 4.27, 4.30, 4.34, 4.6, 4.8])
    _restyle(lon)
    styles = [c["style"] for c in lon["rows"][0]["cells"]]
    assert styles[2] == styles[3] == styles[4]
    # 4.3 is this table's middle value, so it is white
    assert styles[3] == ""
    # the ends are still red and blue
    assert "178,24,43" in styles[0] and "33,102,172" in styles[-1]


def test_single_cell_helpers_use_the_printed_value():
    assert heat_div(4.27, 3.4, 4.3, 4.8) == heat_div(4.34, 3.4, 4.3, 4.8)
    assert heat_mean(4.27) == heat_mean(4.34)
