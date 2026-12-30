import httpx
import pytest

from api.scrapers import events
from routers.shared_handlers import get_events_data

pytestmark = pytest.mark.asyncio


@pytest.fixture
def mock_page(monkeypatch):
    async def uncached(ttl, producer, *args):
        return await producer()

    monkeypatch.setattr(events.cache_manager, "get_or_create_async", uncached)
    monkeypatch.setattr(events, "get_http_client", lambda: None)

    def install(expected_url, html, status=200):
        async def fetch(url, client):
            assert url == expected_url
            return httpx.Response(status, text=html)

        monkeypatch.setattr(events, "fetch_with_retries", fetch)

    return install


async def test_upcoming_includes_ongoing_but_excludes_completed(mock_page):
    mock_page(events.VLR_EVENTS_URL, """
        <div><div class="wf-label mod-large mod-upcoming">Upcoming events</div>
        <a class="event-item" href="/event/1/a"><span class="event-item-desc-item-status">ongoing</span></a>
        <a class="event-item" href="/event/2/b"><span class="event-item-desc-item-status">upcoming</span></a></div>
        <div><div class="wf-label mod-large mod-completed">Completed events</div>
        <a class="event-item" href="/event/3/c"></a></div>
    """)
    result = await get_events_data("upcoming", 1)
    assert [item["status"] for item in result["data"]["segments"]] == ["ongoing", "upcoming"]


@pytest.mark.parametrize("heading, expected", [("Live", ["2"]), ("Completed", [])])
async def test_live_uses_only_matching_sidebar_card(mock_page, heading, expected):
    mock_page(events.VLR_BASE_URL, f"""
        <div class="js-home-events">
        <h1 class="wf-label mod-sidebar">Upcoming Events</h1>
        <div class="wf-module wf-card mod-sidebar"><a class="event-item" href="/event/1/a"></a></div>
        <h1 class="wf-label mod-sidebar">{heading} Events</h1>
        <div class="wf-module wf-card mod-sidebar"><a class="event-item" href="/event/2/b"></a></div>
        </div>
    """)
    result = await get_events_data("live", 1)
    assert [item["event_id"] for item in result["data"]["segments"]] == expected


async def test_live_reports_homepage_failure(mock_page):
    mock_page(events.VLR_BASE_URL, "", 503)
    result = await get_events_data("live", 1)
    assert result["data"]["status"] == 503
