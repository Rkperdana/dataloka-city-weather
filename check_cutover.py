import inspect
from io import BytesIO
from PIL import Image
from weather_jakarta import batch, engine

expected = {
    "Jakarta", "Bekasi", "Depok", "Tangerang", "Bogor", "Bandung",
    "Cirebon", "Semarang", "Surakarta", "Yogyakarta", "Surabaya", "Malang",
}
shards = [batch.targets(shard) for shard in range(4)]
assert all(len(shard) == 3 for shard in shards)
cities = [city for shard in shards for city in shard]
assert len(cities) == len(set(cities)) == 12
assert set(cities) == expected
assert expected <= set(engine.CITY_AREAS)
for city in cities:
    rows = engine.CITY_AREAS[city]
    assert len(rows) == len({r[2] for r in rows}) == 5
for key in engine.ASSET_KEYS:
    jpeg = engine.cover({"asset": key})
    assert Image.open(BytesIO(jpeg)).size == (1600, 900)
    assert len(jpeg) <= 500_000
assert "wp.call" not in inspect.getsource(engine.cover)
print("All 12 publishing targets and 13 cover templates validated without WordPress.")
