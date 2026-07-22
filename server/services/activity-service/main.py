import os
import re
from typing import List, Optional, Dict, Any, Tuple
from fastapi import FastAPI, HTTPException
from langchain_tavily import TavilySearch
from schemas import ActivitySearchRequest, ActivitySearchResponse
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI()

Instrumentator().instrument(app).expose(app)

# Concrete POI-type buckets (tighter than soft "niche backpacker" themes)
POI_BUCKETS = [
    "free beaches and waterfront promenades",
    "local markets and street food areas",
    "bridges viewpoints and scenic lookouts",
    "temples churches mosques and cultural sites",
    "hiking trails snorkeling and outdoor adventure",
    "night food streets and cheap local nightlife",
]

REDDIT_DOMAINS = ["reddit.com"]
BACKPACKER_BLOG_DOMAINS = [
    "thebrokebackpacker.com",
    "nomadicmatt.com",
    "budgetyourtrip.com",
    "lonelyplanet.com",
]
REFERENCE_DOMAINS = ["wikivoyage.org", "wikipedia.org"]

WEAK_HIT_THRESHOLD = 5


def _destination_tokens(destination: str) -> List[str]:
    tokens = [t.lower() for t in re.split(r"[,\s/]+", destination) if len(t) > 2]
    stop = {"the", "and", "city", "island", "province", "region"}
    return [t for t in tokens if t not in stop]


def _mentions_destination(result: Dict[str, Any], destination: str) -> bool:
    dest = destination.strip().lower()
    hay = " ".join(
        [
            str(result.get("title") or ""),
            str(result.get("url") or ""),
            str(result.get("content") or ""),
        ]
    ).lower()
    if dest and dest in hay:
        return True
    tokens = _destination_tokens(destination)
    if not tokens:
        return True
    if len(tokens) == 1:
        return tokens[0] in hay
    return all(t in hay for t in tokens)


def _format_results(label: str, bucket: str, destination: str, results: List[Dict[str, Any]]) -> str:
    block = f"\n--- {label} / '{bucket}' in {destination} ---\n"
    if not results:
        block += "No destination-relevant results for this bucket.\n\n"
        return block
    for result in results:
        title = result.get("title", "N/A")
        content = result.get("content", "No content")
        url = result.get("url", "")
        block += f"Title: {title}\n"
        if url:
            block += f"URL: {url}\n"
        block += f"Content: {content}\n\n"
    return block


def _invoke_search(
    tavily_search,
    query: str,
    domains: Optional[List[str]],
    max_results: int,
) -> List[Dict[str, Any]]:
    invoke_args: Dict[str, Any] = {"query": query}
    if domains:
        invoke_args["include_domains"] = domains
    response_data = tavily_search.invoke(invoke_args)
    if isinstance(response_data, dict):
        results = response_data.get("results", []) or []
    elif isinstance(response_data, list):
        results = response_data
    else:
        results = []
    out = []
    for r in results[:max_results]:
        if isinstance(r, dict):
            out.append(r)
    return out


def _run_bucket_pass(
    tavily_search,
    destination: str,
    domains: Optional[List[str]],
    max_results: int,
    label: str,
    buckets: Optional[List[str]] = None,
) -> Tuple[str, int]:
    summary = ""
    kept = 0
    for bucket in (buckets or POI_BUCKETS):
        query = (
            f'"{destination}" {bucket}. '
            f"Name specific physical places in {destination}, not tours or packages."
        )
        print(f"-> Searching Tavily ({label}) for: {bucket}")
        try:
            raw = _invoke_search(tavily_search, query, domains, max_results)
            filtered = [r for r in raw if _mentions_destination(r, destination)]
            dropped = len(raw) - len(filtered)
            if dropped:
                print(f"   filtered out {dropped} off-destination result(s)")
            kept += len(filtered)
            summary += _format_results(label, bucket, destination, filtered)
        except Exception as e:
            print(f"Tavily Error ({label}) for '{bucket}': {e}")
            summary += f"\n--- {label} / '{bucket}' in {destination} ---\nSearch error.\n\n"
    return summary, kept


def _run_reference_pass(tavily_search, destination: str) -> Tuple[str, int]:
    """Wikivoyage/Wikipedia staples for thin destinations."""
    queries = [
        f"{destination} Wikivoyage see do free attractions",
        f"{destination} cheap things to do beaches markets viewpoints",
    ]
    summary = ""
    kept = 0
    for query in queries:
        print(f"-> Searching Tavily (Reference) for: {query}")
        try:
            raw = _invoke_search(tavily_search, query, REFERENCE_DOMAINS, max_results=5)
            filtered = [r for r in raw if _mentions_destination(r, destination)]
            kept += len(filtered)
            summary += _format_results("Reference", query, destination, filtered)
        except Exception as e:
            print(f"Tavily Error (Reference): {e}")
    return summary, kept


# Lighter bucket sets for domain-restricted passes (latency/cost)
COMMUNITY_BUCKETS = [
    "free beaches and waterfront promenades",
    "local markets and street food areas",
    "bridges viewpoints and scenic lookouts",
    "hiking trails snorkeling and outdoor adventure",
]


@app.post("/search_activities", response_model=ActivitySearchResponse)
def search_activities(request: ActivitySearchRequest):
    print(f"--- Processing Backpacker Activity Search for {request.destination} ---")

    tavily_api_key = os.getenv("TAVILY_API_KEY")
    if not tavily_api_key:
        raise HTTPException(status_code=500, detail="TAVILY_API_KEY not found in environment")

    dest = request.destination
    reddit_search = TavilySearch(max_results=5, api_key=tavily_api_key)
    blog_search = TavilySearch(max_results=3, api_key=tavily_api_key)
    open_search = TavilySearch(max_results=5, api_key=tavily_api_key)
    ref_search = TavilySearch(max_results=5, api_key=tavily_api_key)

    all_text = ""
    total_hits = 0

    text, hits = _run_bucket_pass(
        reddit_search, dest, REDDIT_DOMAINS, 5, "Reddit", buckets=COMMUNITY_BUCKETS
    )
    all_text += text
    total_hits += hits

    text, hits = _run_bucket_pass(
        blog_search, dest, BACKPACKER_BLOG_DOMAINS, 3, "Backpacker blogs", buckets=COMMUNITY_BUCKETS
    )
    all_text += text
    total_hits += hits

    # Always run open-web pass with full POI buckets
    print("-> Running always-on open-web backpacker search")
    text, hits = _run_bucket_pass(open_search, dest, None, 5, "Open web", buckets=POI_BUCKETS)
    all_text += text
    total_hits += hits

    # Seed reference sources when signal is thin
    if total_hits < WEAK_HIT_THRESHOLD:
        print(f"-> Only {total_hits} filtered hits; seeding Wikivoyage/Wikipedia")
        text, hits = _run_reference_pass(ref_search, dest)
        all_text += text
        total_hits += hits

    if total_hits == 0 or "Title:" not in all_text:
        return ActivitySearchResponse(
            text="No relevant activities found from web search.",
            filtered_hits=0,
            signal="weak",
        )

    signal = "strong" if total_hits >= WEAK_HIT_THRESHOLD else "weak"
    print(f"-> Done. filtered_hits={total_hits} signal={signal}")
    return ActivitySearchResponse(
        text=all_text,
        filtered_hits=total_hits,
        signal=signal,
    )
