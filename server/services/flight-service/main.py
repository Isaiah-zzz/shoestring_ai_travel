import os
import requests
import concurrent.futures
from typing import List, Optional, Tuple
from fastapi import FastAPI
from datetime import datetime, timedelta
from pydantic import BaseModel
from schemas import FlightInfo, FlightLeg
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI()

Instrumentator().instrument(app).expose(app)

# Fallback when autocomplete fails or returns nothing useful.
CITY_IATA_FALLBACK = {
    "amsterdam": ["AMS"],
    "paris": ["CDG", "ORY"],
    "london": ["LHR", "LGW", "STN"],
    "new york": ["JFK", "EWR", "LGA"],
    "nyc": ["JFK", "EWR", "LGA"],
    "tokyo": ["NRT", "HND"],
    "rome": ["FCO", "CIA"],
    "barcelona": ["BCN"],
    "madrid": ["MAD"],
    "berlin": ["BER"],
    "munich": ["MUC"],
    "lisbon": ["LIS"],
    "porto": ["OPO"],
    "dublin": ["DUB"],
    "istanbul": ["IST", "SAW"],
    "bangkok": ["BKK", "DMK"],
    "singapore": ["SIN"],
    "hong kong": ["HKG"],
    "dubai": ["DXB"],
    "los angeles": ["LAX"],
    "san francisco": ["SFO"],
    "chicago": ["ORD", "MDW"],
    "miami": ["MIA"],
    "toronto": ["YYZ"],
    "vancouver": ["YVR"],
    "sydney": ["SYD"],
    "melbourne": ["MEL"],
    "seoul": ["ICN", "GMP"],
    "beijing": ["PEK", "PKX"],
    "shanghai": ["PVG", "SHA"],
    "mexico city": ["MEX"],
    "prague": ["PRG"],
    "vienna": ["VIE"],
    "athens": ["ATH"],
    "cairo": ["CAI"],
    "delhi": ["DEL"],
    "mumbai": ["BOM"],
    "budapest": ["BUD"],
    "warsaw": ["WAW"],
    "copenhagen": ["CPH"],
    "stockholm": ["ARN"],
    "oslo": ["OSL"],
    "helsinki": ["HEL"],
    "zurich": ["ZRH"],
    "geneva": ["GVA"],
    "brussels": ["BRU"],
    "milan": ["MXP", "LIN"],
    "venice": ["VCE"],
    "florence": ["FLR"],
    "naples": ["NAP"],
    "seattle": ["SEA"],
    "boston": ["BOS"],
    "washington": ["IAD", "DCA"],
    "atlanta": ["ATL"],
    "dallas": ["DFW"],
    "houston": ["IAH"],
    "denver": ["DEN"],
    "las vegas": ["LAS"],
}


class FlightSearchRequest(BaseModel):
    origin: str
    destination: str
    start_date: str
    end_date: str
    person: int


def _normalize_dates(start_date: str, end_date: str) -> Tuple[str, str]:
    """Ensure dates are YYYY-MM-DD and in the future with end > start."""
    today = datetime.utcnow().date()
    try:
        start = datetime.strptime(start_date[:10], "%Y-%m-%d").date()
    except ValueError:
        start = today + timedelta(days=21)
    try:
        end = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    except ValueError:
        end = start + timedelta(days=5)

    if start < today:
        delta = (end - start).days
        if delta < 1:
            delta = 5
        start = today + timedelta(days=14)
        end = start + timedelta(days=delta)

    if end <= start:
        end = start + timedelta(days=5)

    return start.isoformat(), end.isoformat()


def _location_ids_from_autocomplete(city_name: str) -> List[str]:
    """
    Booking flight search expects IDs like AMS.AIRPORT or AMS.CITY.
    Prefer a CITY id when available (broader search), else top airports.
    """
    print(f"--- Calling Booking.com auto-complete API for {city_name} ---")
    url = "https://booking-com18.p.rapidapi.com/flights/v2/auto-complete"
    headers = {
        "x-rapidapi-key": os.getenv("RAPIDAPI_KEY"),
        "x-rapidapi-host": "booking-com18.p.rapidapi.com",
    }
    try:
        response = requests.get(url, headers=headers, params={"query": city_name}, timeout=20)
        print(f"Autocomplete status for {city_name}: {response.status_code}")
        response.raise_for_status()
        data = response.json()
        locations = data.get("data") or []
        if not locations:
            print(f"Autocomplete empty for {city_name}: {str(data)[:300]}")
            return []

        city_ids: List[str] = []
        airport_ids: List[str] = []

        for location in locations:
            loc_type = (location.get("type") or "").upper()
            code = location.get("code") or location.get("id")
            if not code:
                continue
            code = str(code).upper()
            # Already formatted?
            if ".AIRPORT" in code or ".CITY" in code:
                formatted = code
            elif loc_type == "CITY":
                formatted = f"{code}.CITY"
            elif loc_type == "AIRPORT":
                formatted = f"{code}.AIRPORT"
            else:
                # Unknown type — try as airport if it looks like IATA
                if len(code) == 3 and code.isalpha():
                    formatted = f"{code}.AIRPORT"
                else:
                    continue

            if formatted.endswith(".CITY") and formatted not in city_ids:
                city_ids.append(formatted)
            elif formatted.endswith(".AIRPORT") and formatted not in airport_ids:
                airport_ids.append(formatted)

        # City-level search first (1 id), then at most 2 airports
        ids = city_ids[:1] + airport_ids[:2]
        print(f"Resolved location IDs for {city_name}: {ids}")
        return ids
    except Exception as e:
        print(f"Error finding IATA for {city_name}: {e}")
        return []


def resolve_location_ids(city_name: str) -> List[str]:
    ids = _location_ids_from_autocomplete(city_name)
    if ids:
        return ids

    key = city_name.strip().lower()
    fallback_codes = CITY_IATA_FALLBACK.get(key, [])
    if not fallback_codes:
        # Try partial match, e.g. "Paris, France"
        for city_key, codes in CITY_IATA_FALLBACK.items():
            if city_key in key or key in city_key:
                fallback_codes = codes
                break

    ids = [f"{code}.AIRPORT" for code in fallback_codes[:2]]
    if ids:
        print(f"Using fallback IATA for {city_name}: {ids}")
    return ids


def parse_journey_segment(segment: dict) -> Optional[FlightLeg]:
    try:
        legs = segment.get("legs") or []
        if not legs:
            return None

        departure_airport_info = segment.get("departureAirport") or legs[0].get("departureAirport")
        arrival_airport_info = segment.get("arrivalAirport") or legs[-1].get("arrivalAirport")
        total_time = segment.get("totalTime") or segment.get("totalDuration") or 0
        # Some payloads use seconds, some already minutes
        total_duration_minutes = int(total_time) // 60 if int(total_time) > 1000 else int(total_time)

        first_leg_data = legs[0]
        last_leg_data = legs[-1]

        departure_at_str = first_leg_data.get("departureTime")
        arrival_at_str = last_leg_data.get("arrivalTime")
        carriers = first_leg_data.get("carriersData") or [{}]
        carrier_data = carriers[0] if carriers else {}
        flight_info = first_leg_data.get("flightInfo") or {}
        flight_number = str(flight_info.get("flightNumber", "") or "")
        aircraft_type = segment.get("aircraftType") or first_leg_data.get("cabinClass", "") or ""

        if not all([departure_at_str, arrival_at_str, departure_airport_info, arrival_airport_info]):
            return None

        try:
            departure_time = datetime.fromisoformat(departure_at_str.replace("Z", "+00:00")).strftime("%I:%M %p")
            arrival_time = datetime.fromisoformat(arrival_at_str.replace("Z", "+00:00")).strftime("%I:%M %p")
        except ValueError:
            departure_time = str(departure_at_str)
            arrival_time = str(arrival_at_str)

        departure_airport = f"{departure_airport_info.get('name')} ({departure_airport_info.get('code')})"
        arrival_airport = f"{arrival_airport_info.get('name')} ({arrival_airport_info.get('code')})"
        airline = carrier_data.get("name", "Unknown Airline")

        is_layover = len(legs) > 1
        layover_airport = None
        layover_duration_minutes = None

        if is_layover:
            layover_airport_info = first_leg_data.get("arrivalAirport") or {}
            layover_airport = f"{layover_airport_info.get('name')} ({layover_airport_info.get('code')})"
            try:
                first_leg_arrival = datetime.fromisoformat(
                    first_leg_data.get("arrivalTime", "").replace("Z", "+00:00")
                )
                second_leg_departure = datetime.fromisoformat(
                    legs[1].get("departureTime", "").replace("Z", "+00:00")
                )
                layover_duration_minutes = int(
                    (second_leg_departure - first_leg_arrival).total_seconds() / 60
                )
            except Exception:
                layover_duration_minutes = None

        return FlightLeg(
            departure_time=departure_time,
            arrival_time=arrival_time,
            departure_airport=departure_airport,
            arrival_airport=arrival_airport,
            duration_minutes=total_duration_minutes or 0,
            airline=airline,
            flight_number=f"{carrier_data.get('code', '')}{flight_number}",
            aircraft_type=str(aircraft_type),
            is_layover=is_layover,
            layover_airport=layover_airport,
            layover_duration_minutes=layover_duration_minutes,
        )
    except Exception as e:
        print(f"parse_journey_segment error: {e}")
        return None


def _extract_offers(data: dict) -> list:
    if not data:
        return []
    payload = data.get("data") or data
    if isinstance(payload, list):
        return payload
    for key in ("flightOffers", "flights", "offers", "tripOffers"):
        offers = payload.get(key)
        if offers:
            return offers
    aggregation = payload.get("aggregation") or {}
    return aggregation.get("flightOffers") or []


def _extract_price(offer: dict) -> float:
    price_breakdown = offer.get("priceBreakdown") or offer.get("price") or {}
    if isinstance(price_breakdown, (int, float)):
        return float(price_breakdown)

    total = price_breakdown.get("total") or price_breakdown.get("grossPrice") or price_breakdown
    if isinstance(total, (int, float)):
        return float(total)
    if isinstance(total, dict):
        if "units" in total:
            return float(total.get("units", 0)) + float(total.get("nanos", 0)) / 1e9
        if "value" in total:
            return float(total.get("value", 0))
        if "amount" in total:
            return float(total.get("amount", 0))
    return 0.0


def _extract_segments(offer: dict) -> list:
    segments = offer.get("segments")
    if segments and len(segments) >= 2:
        return segments
    # Alternate shapes
    outbound = offer.get("outbound") or offer.get("departure")
    inbound = offer.get("inbound") or offer.get("return")
    if outbound and inbound:
        return [outbound, inbound]
    trips = offer.get("trips") or []
    if len(trips) >= 2:
        return trips
    return segments or []


def fetch_flight_data(origin, dest, start_date, end_date, person, headers):
    url = "https://booking-com18.p.rapidapi.com/flights/v2/search-roundtrip"
    querystring = {
        "departId": origin,
        "arrivalId": dest,
        "departDate": start_date,
        "returnDate": end_date,
        "adults": str(max(1, person)),
        "sort": "CHEAPEST",
        "currency_code": "EUR",
        "cabinClass": "ECONOMY",
    }
    print(f"Parallel Request: {origin} -> {dest} ({start_date} / {end_date})")
    try:
        response = requests.get(url, headers=headers, params=querystring, timeout=30)
        print(f"Flight search status {origin}->{dest}: {response.status_code}")
        if response.status_code != 200:
            print(f"Flight search body: {response.text[:400]}")
            return None
        return response.json()
    except Exception as e:
        print(f"API Error for {origin}->{dest}: {e}")
        return None


@app.post("/search", response_model=List[FlightInfo])
def search_flights(request: FlightSearchRequest):
    print(f"Processing flight search request: {request.origin} -> {request.destination}")

    if not os.getenv("RAPIDAPI_KEY"):
        print("ERROR: RAPIDAPI_KEY missing")
        return []

    start_date, end_date = _normalize_dates(request.start_date, request.end_date)
    print(f"Using dates: {start_date} -> {end_date}")

    origin_ids = resolve_location_ids(request.origin)
    destination_ids = resolve_location_ids(request.destination)

    if not origin_ids or not destination_ids:
        print("Could not resolve origin/destination location IDs")
        return []

    # Cap combinations to avoid RapidAPI rate limits (was N×M before).
    origin_ids = origin_ids[:2]
    destination_ids = destination_ids[:2]

    all_flight_options: List[FlightInfo] = []
    headers = {
        "x-rapidapi-key": os.getenv("RAPIDAPI_KEY"),
        "x-rapidapi-host": "booking-com18.p.rapidapi.com",
    }

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(
                fetch_flight_data,
                origin,
                dest,
                start_date,
                end_date,
                request.person,
                headers,
            )
            for origin in origin_ids
            for dest in destination_ids
        ]

        for future in concurrent.futures.as_completed(futures):
            data = future.result()
            if not data:
                continue

            offers = _extract_offers(data)
            print(f"Parsed {len(offers)} offers from one response")
            for offer in offers:
                total_price = _extract_price(offer)
                segments = _extract_segments(offer)
                if not segments or len(segments) < 2:
                    continue

                departure_leg = parse_journey_segment(segments[0])
                return_leg = parse_journey_segment(segments[1])
                if not departure_leg or not return_leg:
                    continue

                total_duration = departure_leg.duration_minutes + return_leg.duration_minutes
                all_flight_options.append(
                    FlightInfo(
                        price=total_price or 0.0,
                        departure_leg=departure_leg,
                        return_leg=return_leg,
                        total_duration_minutes=total_duration,
                    )
                )

    if not all_flight_options:
        print("No parseable flight options after all searches")
        return []

    # Prefer priced options; keep free/unknown price only if nothing else
    priced = [f for f in all_flight_options if f.price > 0]
    options = priced or all_flight_options
    options.sort(key=lambda x: x.price + (x.total_duration_minutes * 0.05))

    print(f"Found {len(options)} flights. Returning top 10.")
    return options[:10]
