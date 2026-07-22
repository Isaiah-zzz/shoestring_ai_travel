import os
import requests
from typing import List, Optional, Tuple
from fastapi import FastAPI
from datetime import datetime, timedelta
from pydantic import BaseModel
from schemas import HotelInfo
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI()

Instrumentator().instrument(app).expose(app)


class HotelSearchRequest(BaseModel):
    destination: str
    start_date: str
    end_date: str
    person: int


def _normalize_dates(start_date: str, end_date: str) -> Tuple[str, str]:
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
        delta = max((end - start).days, 1)
        start = today + timedelta(days=14)
        end = start + timedelta(days=delta)

    if end <= start:
        end = start + timedelta(days=5)

    return start.isoformat(), end.isoformat()


def find_location_candidates(city_name: str) -> List[str]:
    """Return ranked location IDs, preferring CITY / DESTINATION over hotels."""
    print(f"--- Finding Location ID for {city_name} ---")
    url = "https://booking-com18.p.rapidapi.com/stays/auto-complete"
    headers = {
        "x-rapidapi-key": os.getenv("RAPIDAPI_KEY"),
        "x-rapidapi-host": "booking-com18.p.rapidapi.com",
    }
    try:
        response = requests.get(url, headers=headers, params={"query": city_name}, timeout=20)
        print(f"Stays autocomplete status: {response.status_code}")
        response.raise_for_status()
        data = response.json()
        items = data.get("data") or []
        if not items:
            print(f"No location candidates for {city_name}: {str(data)[:300]}")
            return []

        preferred: List[str] = []
        secondary: List[str] = []

        for item in items:
            loc_id = item.get("id") or item.get("dest_id") or item.get("destinationId")
            if loc_id is None:
                continue
            loc_id = str(loc_id)
            loc_type = (
                item.get("type")
                or item.get("dest_type")
                or item.get("destinationType")
                or ""
            ).lower()

            # API returns short codes: ci=city, di=district, ai=airport, etc.
            if loc_type in ("city", "ci", "destination", "region", "district", "di"):
                if loc_id not in preferred:
                    preferred.append(loc_id)
            else:
                if loc_id not in secondary:
                    secondary.append(loc_id)

        ranked = preferred + secondary
        print(f"Location candidates for {city_name}: {ranked[:5]}")
        return ranked[:3]
    except Exception as e:
        print(f"Location ID Error: {e}")
        return []


def _extract_price(hotel_data: dict) -> Tuple[float, float]:
    price_breakdown = hotel_data.get("priceBreakdown") or hotel_data.get("price") or {}
    total_price = 0.0
    price_per_night = 0.0

    gross = price_breakdown.get("grossPrice") if isinstance(price_breakdown, dict) else None
    if isinstance(gross, dict):
        total_price = float(gross.get("value") or gross.get("amount") or 0)
    elif isinstance(gross, (int, float)):
        total_price = float(gross)

    excluded = price_breakdown.get("excludedPrice") if isinstance(price_breakdown, dict) else None
    if isinstance(excluded, dict):
        price_per_night = float(excluded.get("value") or excluded.get("amount") or 0)
    elif isinstance(excluded, (int, float)):
        price_per_night = float(excluded)

    if total_price <= 0:
        for key in ("price", "minPrice", "totalPrice", "grossPrice"):
            val = hotel_data.get(key)
            if isinstance(val, (int, float)) and val > 0:
                total_price = float(val)
                break
            if isinstance(val, dict):
                candidate = val.get("value") or val.get("amount") or val.get("units")
                if candidate:
                    total_price = float(candidate)
                    break

    return round(price_per_night, 2), round(total_price, 2)


def search_hotels_for_location(
    location_id: str,
    start_date: str,
    end_date: str,
    person: int,
    sort_by: str,
) -> List[HotelInfo]:
    url = "https://booking-com18.p.rapidapi.com/stays/search"
    adults = max(1, person)
    rooms = 1 if adults <= 2 else (adults + 1) // 2

    querystring = {
        "locationId": location_id,
        "checkinDate": start_date,
        "checkoutDate": end_date,
        "adults": str(adults),
        "rooms": str(rooms),
        "sortBy": sort_by,
        "currencyCode": "EUR",
        "units": "metric",
    }
    headers = {
        "x-rapidapi-key": os.getenv("RAPIDAPI_KEY"),
        "x-rapidapi-host": "booking-com18.p.rapidapi.com",
    }

    print(f"Searching hotels id={location_id} sort={sort_by} rooms={rooms}")
    response = requests.get(url, headers=headers, params=querystring, timeout=30)
    print(f"Hotel search status: {response.status_code}")
    if response.status_code != 200:
        print(f"Hotel search body: {response.text[:400]}")
        return []

    data = response.json()
    hotels = data.get("data") or data.get("result") or data.get("hotels") or []
    if isinstance(hotels, dict):
        hotels = hotels.get("hotels") or hotels.get("results") or []

    results: List[HotelInfo] = []
    for hotel_data in hotels[:15]:
        price_per_night, total_price = _extract_price(hotel_data)
        # Skip entries with no usable price — they break budget logic
        if total_price <= 0 and price_per_night <= 0:
            continue

        photo_url = None
        photos = hotel_data.get("photoUrls") or hotel_data.get("photos") or []
        if photos:
            first = photos[0]
            photo_url = first if isinstance(first, str) else first.get("url")

        lat = hotel_data.get("latitude")
        lon = hotel_data.get("longitude")
        static_map_url = None
        if lat and lon:
            static_map_url = (
                f"https://staticmap.openstreetmap.de/staticmap.php"
                f"?center={lat},{lon}&zoom=15&size=600x300&marker={lat},{lon},red-pushpin"
            )

        name = (
            hotel_data.get("name")
            or hotel_data.get("hotelName")
            or hotel_data.get("propertyName")
            or "Unknown Hotel"
        )
        rating = hotel_data.get("reviewScore") or hotel_data.get("rating") or 0
        review_count = hotel_data.get("reviewCount") or hotel_data.get("reviewsCount") or 0
        rating_word = hotel_data.get("reviewScoreWord") or hotel_data.get("ratingWord") or ""

        results.append(
            HotelInfo(
                hotel_name=name,
                price_per_night=price_per_night,
                total_price=total_price if total_price > 0 else price_per_night,
                rating=float(rating or 0),
                review_count=int(review_count or 0),
                rating_word=str(rating_word or ""),
                main_photo_url=photo_url,
                static_map_url=static_map_url,
            )
        )

    return results


@app.post("/search", response_model=List[HotelInfo])
def search_hotels(request: HotelSearchRequest):
    print(f"Processing hotel search for: {request.destination}")

    if not os.getenv("RAPIDAPI_KEY"):
        print("ERROR: RAPIDAPI_KEY missing")
        return []

    start_date, end_date = _normalize_dates(request.start_date, request.end_date)
    print(f"Using dates: {start_date} -> {end_date}")

    location_ids = find_location_candidates(request.destination)
    if not location_ids:
        print("Location ID not found.")
        return []

    # Try city IDs first; fall back across sort modes if a sort returns empty.
    sort_modes = ["price", "bayesian_review_score", "popularity"]
    all_results: List[HotelInfo] = []

    try:
        for location_id in location_ids:
            for sort_by in sort_modes:
                results = search_hotels_for_location(
                    location_id, start_date, end_date, request.person, sort_by
                )
                if results:
                    print(f"Found {len(results)} hotels (id={location_id}, sort={sort_by}).")
                    # Prefer cheaper options first for reliability of budget planning
                    results.sort(key=lambda h: h.total_price or h.price_per_night)
                    return results[:10]
            print(f"No hotels for location {location_id}, trying next candidate...")

        print("No hotels found for any location candidate.")
        return all_results
    except Exception as e:
        print(f"Hotel API Error: {e}")
        return []
