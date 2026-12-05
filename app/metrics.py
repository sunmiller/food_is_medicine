from time import perf_counter

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send


DURATION_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120)
HTTP_REQUESTS = Counter(
    "food_http_requests_total",
    "HTTP requests handled by the application.",
    ("method", "route", "status"),
)
HTTP_DURATION = Histogram(
    "food_http_request_duration_seconds",
    "Time spent handling HTTP requests, including response transmission.",
    ("method", "route"),
    buckets=DURATION_BUCKETS,
)
SEARCHES = Counter(
    "food_searches_total",
    "Food searches by entry point and outcome.",
    ("source", "outcome"),
)
SEARCH_DURATION = Histogram(
    "food_search_duration_seconds",
    "Time spent processing food searches.",
    ("source",),
    buckets=DURATION_BUCKETS,
)

for source in ("form", "api"):
    for outcome in ("results", "empty", "error"):
        SEARCHES.labels(source=source, outcome=outcome)
    SEARCH_DURATION.labels(source=source)


def metrics_response() -> Response:
    return Response(content=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


class MetricsMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        start = perf_counter()
        status = 500

        async def send_with_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        finally:
            route = scope.get("route")
            route_path = getattr(route, "path", None) or "unmatched"
            method = scope["method"]
            if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
                method = "OTHER"
            HTTP_REQUESTS.labels(method=method, route=route_path, status=str(status)).inc()
            HTTP_DURATION.labels(method=method, route=route_path).observe(perf_counter() - start)
