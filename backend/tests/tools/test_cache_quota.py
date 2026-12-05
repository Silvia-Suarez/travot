from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

from app.services.cache import Cache, InMemoryCacheStore, make_key
from app.services.quota import InMemoryUsageStore, Quota, hour_period, month_period
from app.tools.links import flight_search_url, hotel_search_url

from .conftest import Clock


def test_key_is_normalized() -> None:
    a = make_key("flights", {"origin": "BOG ", "date": "2027-03-10", "x": None})
    b = make_key("flights", {"date": "2027-03-10", "origin": "bog"})
    assert a == b
    assert a != make_key("lodging", {"origin": "bog", "date": "2027-03-10"})


async def test_get_or_fetch_caches_until_ttl(clock: Clock) -> None:
    cache = Cache(InMemoryCacheStore(), clock=clock)
    calls = 0

    async def fetch():
        nonlocal calls
        calls += 1
        return {"v": calls}

    v1, hit1 = await cache.get_or_fetch("flights", {"q": 1}, fetch)
    v2, hit2 = await cache.get_or_fetch("flights", {"q": 1}, fetch)
    assert (v1, hit1, v2, hit2, calls) == ({"v": 1}, False, {"v": 1}, True, 1)

    clock.now += timedelta(hours=6, seconds=1)  # flights TTL = 6 h
    v3, hit3 = await cache.get_or_fetch("flights", {"q": 1}, fetch)
    assert (v3, hit3, calls) == ({"v": 2}, False, 2)


async def test_none_is_not_cached(cache: Cache) -> None:
    async def fetch():
        return None

    await cache.get_or_fetch("geocode", {"q": "x"}, fetch)
    assert await cache.get("geocode", {"q": "x"}) is None


async def test_rates_ttl_24h_geocode_30d(cache: Cache, clock: Clock) -> None:
    await cache.set("rates", {"b": "COP"}, {"r": 1})
    await cache.set("geocode", {"q": "x"}, [1])
    clock.now += timedelta(hours=23)
    assert await cache.get("rates", {"b": "COP"}) == {"r": 1}
    clock.now += timedelta(hours=2)
    assert await cache.get("rates", {"b": "COP"}) is None
    clock.now += timedelta(days=28)
    assert await cache.get("geocode", {"q": "x"}) == [1]


async def test_quota_degrades_at_ratio(clock: Clock) -> None:
    usage = InMemoryUsageStore()
    quota = Quota(usage, monthly_limit=250, hourly_limit=50, degrade_ratio=0.9, clock=clock)
    for _ in range(45):  # floor(50 * 0.9) = 45 per hour
        assert await quota.try_acquire()
    assert not await quota.try_acquire()
    assert await usage.get("serpapi", hour_period(clock.now)) == 45
    assert await usage.get("serpapi", month_period(clock.now)) == 45

    clock.now += timedelta(hours=1)  # new hour, monthly budget still left
    assert await quota.try_acquire()


async def test_quota_monthly_cap(clock: Clock) -> None:
    usage = InMemoryUsageStore()
    usage.counts[("serpapi", month_period(clock.now))] = 225  # floor(250 * 0.9)
    quota = Quota(usage, monthly_limit=250, hourly_limit=50, clock=clock)
    assert not await quota.available()


async def test_quota_store_error_means_no_spend(clock: Clock) -> None:
    class Broken(InMemoryUsageStore):
        async def get(self, provider, period):
            raise RuntimeError("db down")

    assert not await Quota(Broken(), monthly_limit=250, hourly_limit=50).try_acquire()


def test_prefilled_links() -> None:
    url = flight_search_url("bog", "CTG", date(2027, 3, 10), date(2027, 3, 14), 2, "COP")
    qs = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.google.com/travel/flights?")
    assert qs["q"] == ["Flights from BOG to CTG on 2027-03-10 through 2027-03-14 for 2 adults"]
    assert qs["curr"] == ["COP"]

    url = hotel_search_url("Cartagena", date(2027, 3, 10), date(2027, 3, 14), 2)
    qs = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.google.com/travel/hotels/Cartagena?")
    assert qs["checkin"] == ["2027-03-10"] and qs["checkout"] == ["2027-03-14"]
    assert qs["adults"] == ["2"]
