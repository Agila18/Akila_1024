"""
modules/news_aggregator.py
Fetches live news from Tavily + NewsAPI + GDELT + Serper
for logistics disruptions across India.
"""

import os
import sys
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

TAVILY_API_KEY  = os.getenv("TAVILY_API_KEY", "")
NEWS_API_KEY    = os.getenv("NEWS_API_KEY", "")
SERPER_API_KEY  = os.getenv("SERPER_API_KEY", "")


def fetch_tavily_news(query, max_results=5):
    """Fetch news via Tavily AI search."""
    if not TAVILY_API_KEY:
        return []
    try:
        url = "https://api.tavily.com/search"
        payload = {
            "api_key":        TAVILY_API_KEY,
            "query":          query,
            "search_depth":   "basic",
            "include_answer": False,
            "max_results":    max_results
        }
        resp = requests.post(url, json=payload,
                             timeout=10)
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for r in data.get("results", []):
            results.append({
                "headline": r.get("title", ""),
                "source":   r.get("url", ""),
                "snippet":  r.get("content", "")[:200]
            })
        return results
    except Exception as e:
        print(f"Tavily error: {e}")
        return []


def fetch_newsapi_headlines(query, max_results=5):
    """Fetch news via NewsAPI."""
    if not NEWS_API_KEY:
        return []
    try:
        url = "https://newsapi.org/v2/everything"
        params = {
            "q":        query,
            "apiKey":   NEWS_API_KEY,
            "language": "en",
            "pageSize": max_results,
            "sortBy":   "publishedAt"
        }
        resp = requests.get(url, params=params,
                            timeout=10)
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for a in data.get("articles", []):
            results.append({
                "headline": a.get("title",""),
                "source":   a.get("url",""),
                "snippet":  (a.get("description","")
                             or "")[:200]
            })
        return results
    except Exception as e:
        print(f"NewsAPI error: {e}")
        return []


def fetch_serper_news(query, max_results=5):
    """Fetch news via Serper (Google News)."""
    if not SERPER_API_KEY:
        return []
    try:
        url = "https://google.serper.dev/news"
        headers = {
            "X-API-KEY":    SERPER_API_KEY,
            "Content-Type": "application/json"
        }
        payload = {"q": query, "num": max_results}
        resp = requests.post(url,
                             headers=headers,
                             json=payload,
                             timeout=10)
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for n in data.get("news", []):
            results.append({
                "headline": n.get("title",""),
                "source":   n.get("link",""),
                "snippet":  n.get("snippet","")[:200]
            })
        return results
    except Exception as e:
        print(f"Serper error: {e}")
        return []


def get_disruption_news(city=None, max_per_source=5):
    """
    Master function: aggregates news from all sources.
    Returns deduplicated list of headline dicts.
    """
    queries = [
        f"India highway road block flood accident"
        f" {city if city else ''}",
        f"India truck lorry delay strike NH"
        f" {city if city else ''}",
        f"India logistics supply chain disruption"
        f" {city if city else ''}"
    ]

    all_news = []
    seen     = set()

    for q in queries:
        for fn in [fetch_tavily_news,
                   fetch_newsapi_headlines,
                   fetch_serper_news]:
            results = fn(q, max_per_source)
            for r in results:
                h = r.get("headline","")
                if h and h not in seen:
                    seen.add(h)
                    all_news.append(r)

    # Fallback mock headlines for demo
    if not all_news:
        all_news = _mock_headlines(city)

    return all_news


def _mock_headlines(city=None):
    """Mock data for demo / offline mode."""
    city = city or "Chennai"
    return [
        {
            "headline": (
                f"Heavy rains cause flooding on "
                f"NH44 near {city}, trucks stranded"),
            "source":   "mock://hindubusinessline",
            "snippet":  "Flash floods reported..."
        },
        {
            "headline": (
                f"Transport strike called near "
                f"{city} — highway affected"),
            "source":   "mock://timesofindia",
            "snippet":  "Truckers union strike..."
        },
        {
            "headline": (
                f"Major road accident blocks "
                f"highway near {city}"),
            "source":   "mock://ndtv",
            "snippet":  "Multi-vehicle accident..."
        }
    ]
