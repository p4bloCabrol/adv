"""Google Places API (New), Text Search: venues for the plans (D-06, D-22).

Nothing from here is stored except place_id. The field mask decides the price of each call
(D-22): change it only with a new decision.
"""

from __future__ import annotations

import math
import os

import httpx

from ingestion.models import City

SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join(
    f"places.{name}"
    for name in (
        "id",
        "displayName",
        "formattedAddress",
        "location",
        "googleMapsUri",
        "rating",
        "userRatingCount",
        "priceLevel",
        "regularOpeningHours",
        "goodForChildren",
        "reviews",
    )
)
MAX_RESULTS = 5
MAX_REVIEWS = 5
MAX_REVIEW_CHARS = 300
SEARCH_RADIUS_METERS = 8000.0
CITY_RADIUS_KM = 15.0  # a place farther than this from both centers is dropped
TIMEOUT_SECONDS = 15.0
CITY_CENTERS = {
    City.PARANA: (-31.7319, -60.5238),
    City.SANTA_FE: (-31.6333, -60.7000),
}


class PlacesError(Exception):
    """Places could not answer: no key, a network error or an error status."""


def search_text(query: str, city: City, client: httpx.Client | None = None) -> list[dict]:
    """Up to MAX_RESULTS venues for `query` near `city`, reduced to the fields the agent uses."""
    key = os.environ.get("GOOGLE_PLACES_API_KEY")
    if not key:
        raise PlacesError("GOOGLE_PLACES_API_KEY is not set")
    latitude, longitude = CITY_CENTERS[city]
    body = {
        "textQuery": query,
        "languageCode": "es",
        "regionCode": "AR",
        "pageSize": MAX_RESULTS,
        "locationBias": {
            "circle": {
                "center": {"latitude": latitude, "longitude": longitude},
                "radius": SEARCH_RADIUS_METERS,
            }
        },
    }
    headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK}
    http = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    try:
        response = http.post(SEARCH_URL, json=body, headers=headers)
    except httpx.HTTPError as error:
        raise PlacesError(f"network error: {error}") from error
    finally:
        if client is None:
            http.close()
    if response.status_code != 200:
        raise PlacesError(f"Places answered {response.status_code}")
    try:
        found = response.json().get("places", [])
    except (ValueError, AttributeError) as error:  # not JSON, or not a JSON object
        raise PlacesError("Places answered something that is not its JSON") from error
    return [_reduce(place) for place in found[:MAX_RESULTS]]


def city_near(location: dict | None) -> City | None:
    """Paraná or Santa Fe if the place is within CITY_RADIUS_KM of its center; else None.

    By distance, not by the address text: short addresses ("Ruta 168 km 0, Santa Fe") have
    no city part, and towns like Villa Paranacito contain the city's name (found in review).
    The coordinates are only read here, never stored (D-06).
    """
    if not location:
        return None
    try:
        latitude, longitude = float(location["latitude"]), float(location["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    for city, (lat, lng) in CITY_CENTERS.items():
        if _km(latitude, longitude, lat, lng) <= CITY_RADIUS_KM:
            return city
    return None


def _km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


def _reduce(place: dict) -> dict:
    """Only the fields the agent needs; review text cut short and kept as data (D-18)."""
    reviews = [
        {
            "rating": review.get("rating"),
            "when": review.get("relativePublishTimeDescription"),
            "text": ((review.get("text") or {}).get("text") or "")[:MAX_REVIEW_CHARS],
        }
        for review in (place.get("reviews") or [])[:MAX_REVIEWS]
    ]
    return {
        "place_id": place.get("id"),
        "name": (place.get("displayName") or {}).get("text"),
        "address": place.get("formattedAddress") or None,
        "city": city_near(place.get("location")),
        "maps_url": place.get("googleMapsUri"),
        "rating": place.get("rating"),
        "rating_count": place.get("userRatingCount"),
        "price_level": place.get("priceLevel"),
        "good_for_children": place.get("goodForChildren"),
        "opening_hours": (place.get("regularOpeningHours") or {}).get("weekdayDescriptions"),
        "reviews": reviews,
    }
