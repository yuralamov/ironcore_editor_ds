"""Overpass API: запрос, загрузка через зеркала, парсинг ответа."""
import json
from typing import Dict, List, Tuple

from core.importers import net


def build_overpass_query(
    south: float, west: float, north: float, east: float, timeout_sec: int = 30
) -> str:
    """Строит QL-запрос Overpass для квадрата (south,west)-(north,east)."""
    bbox = f"{south:.6f},{west:.6f},{north:.6f},{east:.6f}"
    return f"""
[out:json][timeout:{timeout_sec}];
(
  way["highway"~"primary|secondary|tertiary|residential|unclassified|track"]({bbox});
  way["waterway"~"river|stream|canal"]({bbox});
  way["natural"="water"]({bbox});
  way["landuse"="forest"]({bbox});
  way["natural"="wood"]({bbox});
  way["building"]({bbox});
);
out body;
>;
out skel qt;
(
  relation["landuse"="forest"]({bbox});
  relation["natural"="wood"]({bbox});
);
out center;
"""


def fetch_osm(query: str) -> dict:
    """POST-запрос к Overpass через зеркала. Возвращает JSON-словарь."""
    encoded = {"data": query}

    def _try(mirror_url: str) -> dict:
        raw = net.http_post_form(mirror_url, encoded)
        return json.loads(raw.decode("utf-8"))

    try:
        return net.try_mirrors(net.OVERPASS_MIRRORS, _try)
    except Exception as e:
        raise RuntimeError(f"All Overpass mirrors failed: {e}") from e


def parse_osm_response(osm: dict) -> Tuple[Dict[int, Tuple[float, float]], List[dict]]:
    nodes: Dict[int, Tuple[float, float]] = {}
    ways: List[dict] = []
    for el in osm.get("elements", []):
        if el.get("type") == "node":
            nodes[el["id"]] = (el["lat"], el["lon"])
        elif el.get("type") == "way":
            ways.append(el)
    return nodes, ways


def parse_osm_relations(osm: dict) -> List[dict]:
    return [
        el for el in osm.get("elements", [])
        if el.get("type") == "relation" and "center" in el
    ]
