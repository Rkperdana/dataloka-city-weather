import inspect
from io import BytesIO
from datetime import datetime
from PIL import Image
from weather_jakarta import batch, engine

expected = {
    "Bandung", "Makassar", "Semarang", "Tangerang", "Palembang", "Medan",
    "Bekasi", "Pekanbaru", "Denpasar", "Surakarta", "Bandar Lampung", "Tangerang Selatan",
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

# Use the same timestamps across all samples; never infer weather from missing rows.
now = datetime(2026, 12, 15, 10, 30, tzinfo=engine.TZ)
samples = [dict(village=f"Uji {n}", slots=[dict(hour=9, desc="Hujan"),
           dict(hour=12, desc="Hujan Petir" if n < 3 else "Berawan"),
           dict(hour=15, desc="Berawan")]) for n in range(5)]
summary = engine.outdoor_planning_summary(samples, now, "WIB")
assert "12.00 WIB" in summary and "3 dari 5" in summary and "15.00 WIB" in summary and "09.00" not in summary
for sample in samples: sample["slots"] = [dict(hour=12, desc="Berawan")]
assert "tidak mencantumkan hujan" in engine.outdoor_planning_summary(samples, now, "WIB")
samples[-1]["slots"] = [dict(hour=15, desc="Berawan")]
assert not engine.outdoor_planning_summary(samples, now, "WIB")
print("Outdoor summary validates overlap, rain and remaining hours.")
