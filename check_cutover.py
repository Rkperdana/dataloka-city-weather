import inspect
from io import BytesIO
from PIL import Image
from weather_jakarta import batch, engine

cities = [city for shard in range(4) for city in batch.targets(shard)]
assert len(cities) == len(set(cities)) == 52
assert set(cities) == set(engine.CITY_AREAS)
for city in cities:
    rows = engine.CITY_AREAS[city]
    assert len(rows) == len({r[2] for r in rows}) == 5
for key in engine.ASSET_KEYS:
    jpeg = engine.cover({"asset": key})
    assert Image.open(BytesIO(jpeg)).size == (1600, 900)
    assert len(jpeg) <= 500_000
assert "wp.call" not in inspect.getsource(engine.cover)
print("All 52 targets and 13 cover templates validated without WordPress.")
