import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request

WP_BASE = "https://dataloka.id/wp-json/wp/v2"

class WPClient:
    def __init__(self, username, password):
        if not username or not password:
            raise ValueError("Missing DATALOKA_WP_USERNAME or DATALOKA_WP_APP_PASSWORD")
        self.auth = "Basic " + base64.b64encode(
            f"{username}:{password}".encode("utf-8")
        ).decode("ascii")

    def call(self, method, route, params=None, payload=None):
        url = WP_BASE + "/" + route
        if params:
            url += "?" + urllib.parse.urlencode(params)
        body = None if payload is None else json.dumps(
            payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, method=method, headers={
            "Authorization": self.auth,
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
        })
        req.add_unredirected_header(
            "User-Agent", os.getenv("BOT_UA", "").strip() or "DatalokaEditorialPublisher/1.0"
        )
        try:
            with urllib.request.urlopen(req, timeout=35) as r:
                return json.loads(r.read(2_000_000).decode("utf-8"))
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"WordPress HTTP {err.code} for {method} {route}") from None

    def find_slug(self, slug):
        matches = self.call("GET", "posts", {
            "slug": slug, "status": "any", "context": "edit", "per_page": 5
        })
        if not isinstance(matches, list):
            raise ValueError("Unexpected WordPress list response")
        return matches

    def get_post(self, post_id):
        return self.call("GET", f"posts/{int(post_id)}", {"context": "edit"})

    def category_id(self, slug):
        found = self.call("GET", "categories", {"slug": slug, "per_page": 10})
        exact = [x for x in found if x.get("slug") == slug]
        if len(exact) != 1:
            raise RuntimeError(f"WordPress category '{slug}' not found uniquely")
        return int(exact[0]["id"])

