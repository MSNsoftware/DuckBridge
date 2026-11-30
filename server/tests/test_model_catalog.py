from concurrent.futures import ThreadPoolExecutor
import threading
import time
import unittest
from unittest.mock import patch

from support import backend


class CatalogReply:
    status_code = 200

    def json(self):
        return [{"id": "new-model", "name": "New", "entityHasAccess": True,
                 "accessTier": ["free"], "provider": "fixture"}]

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class ModelCatalogTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.addCleanup(patch.stopall)
        patch.multiple(backend, _MODELS_CACHE=None, _MODELS_FULL_CACHE=None,
                       _MODELS_CACHE_TS=0.0, _MODELS_RETRY_AT=0.0, create=True).start()
        patch.object(backend.time, "time", side_effect=lambda: self.now).start()
        patch.object(backend.time, "monotonic", side_effect=lambda: self.now).start()

    def test_concurrent_cold_requests_share_one_upstream_fetch(self):
        barrier = threading.Barrier(4)
        calls = []
        lock = threading.Lock()

        def fetch(*args, **kwargs):
            with lock:
                calls.append(1)
            time.sleep(0.05)
            return CatalogReply()

        def query(_):
            barrier.wait(timeout=2)
            return backend.fetch_models_full()

        with patch.object(backend.requests, "get", side_effect=fetch):
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(query, range(4)))
        self.assertEqual([result["ids"] for result in results], [["new-model"]] * 4)
        self.assertEqual(len(calls), 1, "concurrent cache misses must share a fetch")

    def test_valid_cache_does_not_touch_the_network(self):
        backend._MODELS_CACHE = ["cached"]
        backend._MODELS_FULL_CACHE = [{"id": "cached", "free": True, "tiers": ["free"]}]
        backend._MODELS_CACHE_TS = self.now
        with patch.object(backend.requests, "get", side_effect=AssertionError("unexpected network")) as fetch:
            self.assertEqual(backend.fetch_models_full()["ids"], ["cached"])
            self.assertEqual(fetch.call_count, 0)

    def test_expired_cache_refreshes_and_force_bypasses_fresh_cache(self):
        backend._MODELS_CACHE = ["cached"]
        backend._MODELS_CACHE_TS = self.now - 301
        with patch.object(backend.requests, "get", return_value=CatalogReply()) as fetch:
            self.assertEqual(backend.fetch_models_full()["ids"], ["new-model"])
            self.assertEqual(backend.fetch_models_full()["ids"], ["new-model"])
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(backend.fetch_models_full(force=True)["ids"], ["new-model"])
            self.assertEqual(fetch.call_count, 2)

    def test_network_failure_preserves_stale_catalog_and_backs_off(self):
        backend._MODELS_CACHE = ["cached"]
        backend._MODELS_FULL_CACHE = [{"id": "cached", "free": False, "tiers": ["pro"]}]
        backend._MODELS_CACHE_TS = self.now - 301
        with patch.object(backend.requests, "get", side_effect=backend.requests.Timeout("offline")) as fetch:
            first = backend.fetch_models_full()
            self.now += 1
            second = backend.fetch_models_full()
            self.assertEqual(second, first)
            self.assertEqual(second["ids"], ["cached"])
            self.assertFalse(second["full"][0]["free"])
            self.assertEqual(fetch.call_count, 1, "failed refreshes need a retry backoff")
            self.now += 15
            backend.fetch_models_full()
            self.assertEqual(fetch.call_count, 2)

    def test_force_can_retry_during_failure_backoff(self):
        with patch.object(backend.requests, "get", side_effect=backend.requests.Timeout("offline")):
            self.assertTrue(backend.fetch_models_full()["ids"])
        with patch.object(backend.requests, "get", return_value=CatalogReply()) as fetch:
            self.assertEqual(backend.fetch_models_full(force=True)["ids"], ["new-model"])
            self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
