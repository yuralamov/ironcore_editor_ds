"""Overpass: запрос, парсинг ответа, fetch через mock."""
import json

import pytest

from core.importers import net, osm


@pytest.fixture(autouse=True)
def _reset_http():
    yield
    net.set_http_client(None)


def test_build_query_contains_bbox_and_tags():
    q = osm.build_overpass_query(50.0, 20.0, 51.0, 21.0)
    assert "50.000000,20.000000,51.000000,21.000000" in q
    assert 'way["highway"' in q
    assert 'way["waterway"' in q
    assert 'way["building"]' in q
    assert 'relation["landuse"="forest"]' in q


def test_parse_osm_response_nodes_and_ways():
    data = {
        "elements": [
            {"type": "node", "id": 1, "lat": 54.0, "lon": 24.0},
            {"type": "node", "id": 2, "lat": 54.1, "lon": 24.1},
            {"type": "way", "id": 100, "nodes": [1, 2], "tags": {"highway": "primary"}},
            {"type": "relation", "id": 200, "center": {"lat": 54.05, "lon": 24.05},
             "tags": {"landuse": "forest"}},
        ]
    }
    nodes, ways = osm.parse_osm_response(data)
    assert nodes == {1: (54.0, 24.0), 2: (54.1, 24.1)}
    assert len(ways) == 1
    assert ways[0]["tags"]["highway"] == "primary"


def test_parse_osm_relations_only_with_center():
    data = {
        "elements": [
            {"type": "relation", "id": 1, "center": {"lat": 1.0, "lon": 2.0},
             "tags": {"landuse": "forest"}},
            {"type": "relation", "id": 2, "tags": {"landuse": "forest"}},
        ]
    }
    rels = osm.parse_osm_relations(data)
    assert len(rels) == 1
    assert rels[0]["id"] == 1


def test_fetch_osm_via_mock_http():
    def mock(url, body, headers):
        return json.dumps({
            "elements": [{"type": "node", "id": 1, "lat": 0.0, "lon": 0.0}]
        }).encode("utf-8")

    net.set_http_client(mock)
    result = osm.fetch_osm("[out:json];out;")
    assert "elements" in result


def test_fetch_osm_falls_back_to_mirror():
    calls = []

    def mock(url, body, headers):
        calls.append(url)
        if "overpass-api.de" in url:
            raise IOError("primary down")
        return json.dumps({"elements": []}).encode("utf-8")

    net.set_http_client(mock)
    result = osm.fetch_osm("[out:json];out;")
    assert "elements" in result
    assert len(calls) == 2


def test_fetch_osm_all_mirrors_fail():
    def mock(url, body, headers):
        raise IOError("all down")

    net.set_http_client(mock)
    with pytest.raises(RuntimeError, match="All Overpass mirrors failed"):
        osm.fetch_osm("[out:json];out;")
