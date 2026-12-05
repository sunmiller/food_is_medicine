import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
    from app.main import app
    from app.routers import food


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_search_outcomes_are_recorded_for_both_entry_points(self):
        cases = [
            ("/search", "form", "results", {"results": [{"Food Name": "apple"}]}),
            ("/api/search", "api", "empty", {"message": "No results found"}),
            ("/api/search", "api", "error", RuntimeError("private query")),
        ]
        for path, source, outcome, result in cases:
            with self.subTest(source=source, outcome=outcome):
                labels = {"source": source, "outcome": outcome}
                before = REGISTRY.get_sample_value("food_searches_total", labels)
                query_kwargs = {"side_effect": result} if isinstance(result, Exception) else {"return_value": result}
                with patch.object(food, "run_food_query", **query_kwargs), patch.object(
                    food.query_service, "save_search"
                ):
                    if source == "form":
                        response = self.client.post(path, data={"query": "private query"})
                    else:
                        response = self.client.post(path, json={"query": "private query"})
                self.assertEqual(response.status_code, 400 if outcome == "error" else 200)
                self.assertEqual(REGISTRY.get_sample_value("food_searches_total", labels), before + 1)

    def test_http_metrics_exclude_scrapes_and_unmatched_paths_are_grouped(self):
        labels = {"method": "GET", "route": "unmatched", "status": "404"}
        before = REGISTRY.get_sample_value("food_http_requests_total", labels) or 0
        self.client.get("/private-query-1")
        self.client.get("/private-query-2")
        response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response.headers["content-type"])
        self.assertEqual(REGISTRY.get_sample_value("food_http_requests_total", labels), before + 2)
        self.assertNotIn("private-query", response.text)
        self.assertNotIn("private query", response.text)
        self.assertNotIn('route="/metrics"', response.text)

    def test_unhandled_error_is_counted_as_500(self):
        labels = {"method": "POST", "route": "/search", "status": "500"}
        before = REGISTRY.get_sample_value("food_http_requests_total", labels) or 0
        with patch.object(food.query_service, "save_search"), patch.object(
            food, "run_food_query", side_effect=RuntimeError("failed")
        ):
            response = self.client.post("/search", data={"query": "apple"})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(REGISTRY.get_sample_value("food_http_requests_total", labels), before + 1)


if __name__ == "__main__":
    unittest.main()
