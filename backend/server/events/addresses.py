import json
from hashlib import sha256
from http.client import HTTPException
from re import escape
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdministrator
from server.api import InputSerializer, validated

from .models import Venue


class AddressQuery(InputSerializer):
    q = serializers.CharField(min_length=3, max_length=255)


def parse_point(feature):
    if not isinstance(feature, dict):
        return
    props, geometry = feature.get("properties"), feature.get("geometry")
    if not isinstance(props, dict) or not isinstance(geometry, dict):
        return
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or len(coords) != 2:
        return
    lon, lat = coords
    if not all(type(v) in (int, float) for v in coords) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return
    street = props.get("street") or props.get("name")
    if not street:
        return
    parts = [props.get("state"), props.get("city") or props.get("district") or props.get("county"),
             street, props.get("housenumber")]
    address = ", ".join(dict.fromkeys(value for value in parts if isinstance(value, str) and value))
    if address and len(address) <= 255:
        return {"address": address, "latitude": lat, "longitude": lon}


def photon_addresses(query):
    key = "start:address:" + sha256(query.casefold().encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = urlencode({"q": query, "limit": 10, "layer": ["house", "street"]}, doseq=True)
    req = Request("https://photon.komoot.io/api/?" + params, headers={
        "User-Agent": "StartSports/1.0 (venue address search)", "Accept-Language": "ru",
    })
    try:
        with urlopen(req, timeout=2.5) as response:
            data = json.loads(response.read(256 * 1024))
    except (HTTPException, OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        return None
    results = [point for item in data["features"] if (point := parse_point(item))]
    cache.set(key, results, timeout=900)
    return results


class AddressSuggestions(APIView):
    permission_classes = [IsAdministrator]

    def get(self, request):
        term = validated(AddressQuery, request.query_params)["q"]
        venues = Venue.objects.all()
        for word in term.split():
            pattern = escape(word.strip(","))
            venues = venues.filter(Q(address__iregex=pattern) | Q(name__iregex=pattern))
        local = list(venues.order_by("address").values("address", "latitude", "longitude").distinct()[:6])
        external = photon_addresses(term) if len(local) < 6 else []
        results = {}
        for item in local + (external or []):
            key = item["address"].casefold()
            if key not in results or results[key]["latitude"] is None:
                results[key] = item
        return Response({"suggestions": list(results.values())[:6], "online": external is not None})
