from app.tools.airports import AirportsTool, airport_by_iata, is_international

BOGOTA = (4.711, -74.0721)


async def test_nearest_to_bogota_is_bog():
    result = await AirportsTool().nearest_airports(*BOGOTA)
    assert result[0].iata == "BOG"
    assert result[0].country_code == "CO"
    assert result[0].distance_km < 30
    distances = [a.distance_km for a in result]
    assert distances == sorted(distances)


async def test_limit_respected_and_capped():
    tool = AirportsTool()
    assert len(await tool.nearest_airports(*BOGOTA, limit=2)) == 2
    assert len(await tool.nearest_airports(*BOGOTA, limit=50)) == 5


async def test_excludes_non_commercial():
    result = await AirportsTool().nearest_airports(*BOGOTA, limit=5)
    for a in result:
        assert "heliport" not in a.name.lower()
        assert "air base" not in a.name.lower()


def test_airport_by_iata():
    bog = airport_by_iata("bog")
    assert bog is not None and bog.iata == "BOG" and bog.distance_km == 0
    assert airport_by_iata("ZZZ") is None


def test_is_international():
    assert is_international("BOG", "CTG") is False
    assert is_international("BOG", "MIA") is True
    assert is_international("BOG", "ZZZ") is True
