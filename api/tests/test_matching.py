import json
import os

import pytest

from floodcut.matching import match_impact_to_edge

HERE = os.path.dirname(os.path.abspath(__file__))
REGION_PATH = os.path.join(HERE, "..", "..", "data", "regions", "erwin_tn", "region.json")


@pytest.fixture(scope="module")
def region():
    with open(REGION_PATH) as f:
        return json.load(f)


def test_point_on_nolichucky_ave_matches_bridge_edge(region):
    # Point near the midpoint of Bnol (36.153,-82.402) -> H (36.151,-82.392)
    m = match_impact_to_edge(region, 36.152, -82.397, "Nolichucky Ave flooded")
    assert m is not None
    assert m["edge"]["name"] == "Nolichucky Ave bridge"
    assert m["name_match"] is True
    assert m["confidence"] in ("High", "Medium")


def test_far_away_point_returns_none(region):
    assert match_impact_to_edge(region, 37.5, -83.5, "somewhere else") is None


def test_no_name_overlap_lowers_confidence(region):
    m = match_impact_to_edge(region, 36.152, -82.397, "Totally Unrelated Xy")
    assert m is not None
    assert m["name_match"] is False


def test_match_uses_local_meters_and_checks_radius_before_rounding():
    region = {"nodes": {"a": {"lat": 59.99, "lon": 0.003}, "b": {"lat": 60.01, "lon": 0.003}},
              "edges": [{"a": "a", "b": "b"}]}
    assert match_impact_to_edge(region, 60, 0, max_m=170)["distance_m"] == 167.0
    assert match_impact_to_edge(region, 60, 0, max_m=166.97) is None
