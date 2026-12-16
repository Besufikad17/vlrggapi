import pytest

from api.utils.rate_limiter import SlidingWindowRateLimiter, _match_tier


@pytest.mark.parametrize(
    ("path", "query", "limit"),
    [
        ("/match", "q=upcoming", 120),
        ("/match", "q=live_score", 120),
        ("/match", "q=results", 40),
        ("/match", "q=upcoming_extended", 40),
        ("/match/details", "match_id=595657", 40),
        ("/events", "q=live", 120),
        ("/events/matches", "event_id=1", 120),
        ("/event/123", "", 120),
        ("/team", "id=1&q=stats", 40),
        ("/team/matches", "id=1", 40),
        ("/team/transactions", "id=1", 40),
        ("/news", "", 60),
        ("/stats", "", 20),
    ],
)
def test_route_limits_shared_across_versions(path, query, limit):
    limiter = SlidingWindowRateLimiter()
    tier = _match_tier(path, query)
    assert tier == _match_tier(f"/v2{path}/", query)
    for remaining in reversed(range(limit)):
        assert limiter.check(tier, "client") == (True, remaining, 0)
    assert not limiter.check(tier, "client")[0]


def test_match_counters_are_independent():
    limiter = SlidingWindowRateLimiter()
    feed = _match_tier("/match", "q=live_score")
    pages = _match_tier("/match", "q=results")
    details = _match_tier("/match/details", "match_id=1")
    assert limiter.check(feed, "client")[1] == 119
    assert limiter.check(pages, "client")[1] == 39
    assert limiter.check(details, "client")[1] == 39
    assert limiter.check(_match_tier("/match", "q=upcoming"), "client")[1] == 118


def test_event_and_team_counters_are_separate_from_matches():
    limiter = SlidingWindowRateLimiter()
    for path, remaining in [
        ("/match", 119),
        ("/events", 119),
        ("/v2/event/123", 118),
        ("/events/matches", 117),
        ("/match/details", 39),
        ("/team/matches", 39),
        ("/v2/team", 38),
    ]:
        tier = _match_tier(path, "q=upcoming" if path == "/match" else "")
        assert limiter.check(tier, "client")[1] == remaining
