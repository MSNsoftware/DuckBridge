import unittest
from collections import deque
from unittest.mock import patch

from fastapi.testclient import TestClient

from support import api


class ImageCacheTests(unittest.TestCase):
    def setUp(self):
        self.old_cache = api._image_cache
        self.old_order = api._image_cache_order
        api._image_cache = {}
        api._image_cache_order = deque()
        self.addCleanup(self.restore_cache)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def restore_cache(self):
        api._image_cache = self.old_cache
        api._image_cache_order = self.old_order

    def test_oldest_image_expires_and_last_fifty_remain_retrievable(self):
        generated = 0

        def generate_image(*_args, **_kwargs):
            nonlocal generated
            generated += 1
            return f"jpeg-{generated}".encode()

        urls = []
        with patch.object(api.DuckAI, "generate_image", side_effect=generate_image):
            while generated < 51:
                count = min(4, 51 - generated)
                response = self.client.post("/v1/images/generations", json={"prompt": "fixture", "n": count})
                self.assertEqual(response.status_code, 200)
                urls.extend(item["url"] for item in response.json()["data"])

        self.assertEqual(len(api._image_cache), 51 - 1)
        self.assertEqual(len(api._image_cache_order), 50)
        self.assertEqual(self.client.get(urls[0]).status_code, 404)
        for index, url in enumerate(urls[1:], start=2):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"image {index} should still be cached")
            self.assertEqual(response.content, f"jpeg-{index}".encode())

    def test_cache_stays_consistent_after_multiple_evictions(self):
        generated = 0

        def generate_image(*_args, **_kwargs):
            nonlocal generated
            generated += 1
            return bytes([generated % 256])

        with patch.object(api.DuckAI, "generate_image", side_effect=generate_image):
            for _ in range(14):
                response = self.client.post("/v1/images/generations", json={"prompt": "fixture", "n": 4})
                self.assertEqual(response.status_code, 200)

        self.assertEqual(generated, 56)
        self.assertEqual(len(api._image_cache), 50)
        self.assertEqual(len(api._image_cache_order), 50)
        self.assertEqual(len(set(api._image_cache_order)), 50)
        with api._metrics_lock:
            self.assertEqual(set(api._image_cache_order), set(api._image_cache))


if __name__ == "__main__":
    unittest.main()
