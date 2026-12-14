from datetime import datetime
import argparse
import os
import sys
from weather_jakarta import engine

# Limit scheduled publishing without removing any supported city or changing URLs.
PRODUCTION_CITIES = (
    "Bandung", "Makassar", "Semarang", "Tangerang", "Palembang", "Medan",
    "Bekasi", "Pekanbaru", "Denpasar", "Surakarta", "Bandar Lampung", "Tangerang Selatan",
)

def wp_client():
    return engine.WPClient(os.environ["DATALOKA_WP_USERNAME"], os.environ["DATALOKA_WP_APP_PASSWORD"])

def targets(shard):
    return list(PRODUCTION_CITIES[shard::4])

def check_access():
    wp = wp_client()
    user = wp.call("GET", "users/me", {"context": "edit", "_fields": "id,capabilities"})
    caps = user.get("capabilities") or {}
    if not user.get("id") or not all(caps.get(k) for k in ("edit_posts", "publish_posts", "upload_files")):
        raise RuntimeError("The dedicated WordPress user lacks a required publishing capability")
    wp.category_id("berita")
    # This call is authenticated and read-only, including edit-context support.
    wp.call("GET", "posts", {"context": "edit", "per_page": 1, "_fields": "id"})
    print("WordPress authenticated read-only check passed.")

def run(shard, mode):
    wp = wp_client()
    bad = []
    for city in targets(shard):
        try:
            now = datetime.now(engine.city_tz(city))
            if mode == "missing":
                slug, found = engine.find_forecast(wp, city, now.date())
                if len(found) > 1:
                    raise RuntimeError("Duplicate exact WordPress slug")
                if found and found[0].get("status") == "publish":
                    print("Already published:", slug, flush=True)
                    continue
            sys.argv = ["city-weather", "--city", city, "--publish-scheduled"]
            engine.main()
        except Exception as err:
            print(f"FAILED city={city}, reason={type(err).__name__}", flush=True)
            bad.append(city)
    if bad:
        raise SystemExit("Cities needing review: " + ", ".join(bad))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify-access", action="store_true")
    p.add_argument("--shard", type=int, choices=range(4))
    p.add_argument("--mode", choices=("missing", "update"), default="missing")
    args = p.parse_args()
    if args.verify_access:
        check_access()
    elif args.shard is not None:
        run(args.shard, args.mode)
    else:
        p.error("Choose a shard or verify access")
