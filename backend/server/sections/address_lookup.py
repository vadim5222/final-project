import json
from hashlib import sha256
from re import escape, findall
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from accounts.roles import Role

from .models import Venue

LIMIT = 6
PHOTON_URL = "https://photon.komoot.io/api/"


class AddressQuery(serializers.Serializer):
    q = serializers.CharField(min_length=3, max_length=255)


def photon_addresses(query):
    digest = sha256(query.casefold().encode()).hexdigest()
    key = f"venue-address:{digest}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = urlencode({"q": query, "limit": 12, "lang": "default", "layer": ["house", "street"]}, doseq=True)
    request = Request(f"{PHOTON_URL}?{params}", headers={
        "Accept": "application/json", "User-Agent": "Forma/0.1 (venue address autocomplete)",
    })
    try:
        with urlopen(request, timeout=2.5) as response:
            data = json.loads(response.read(256 * 1024))
    except (OSError, ValueError):
        return None

    words = set(findall(r"\w+", query.casefold()))
    addresses = {}
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        return None
    for feature in data["features"]:
        props = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(props, dict):
            continue
        street = props.get("street")
        if not street and (props.get("type") == "street" or props.get("osm_key") == "highway"):
            street = props.get("name")
        if not street or (props.get("type") == "house" and not props.get("housenumber")):
            continue
        city = props.get("city") or props.get("district") or props.get("county")
        pieces = [props.get("country"), props.get("state"), city, street, props.get("housenumber")]
        address = ", ".join(dict.fromkeys(piece for piece in pieces if isinstance(piece, str) and piece))
        if len(address) <= 255:
            address_words = set(findall(r"\w+", address.casefold()))
            street_words = set(findall(r"\w+", street.casefold()))
            number = str(props.get("housenumber", "")).casefold()
            addresses[address] = (len(words & address_words), number in words, -len(street_words - words))
    addresses = sorted(addresses, key=addresses.get, reverse=True)
    cache.set(key, addresses, timeout=900)
    return addresses


class AddressSuggestionsView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.ADMIN,)

    def get(self, request):
        query = AddressQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        term = " ".join(query.validated_data["q"].split())
        matches = Venue.objects.all()
        for word in term.split():
            pattern = escape(word)
            matches = matches.filter(Q(address__iregex=pattern) | Q(name__iregex=pattern))
        local = list(matches.order_by("address").values_list("address", flat=True).distinct()[:LIMIT])
        external = photon_addresses(term) if len(local) < LIMIT else []
        return Response({
            "suggestions": list(dict.fromkeys(local + (external or [])))[:LIMIT],
            "service_available": external is not None,
        })
