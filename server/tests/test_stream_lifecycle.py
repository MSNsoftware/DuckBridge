import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import unittest
from unittest.mock import patch

from support import api, backend


class RawRequest:
    async def is_disconnected(self):
        return False


class DisconnectedRequest:
    async def is_disconnected(self):
        return True


class StreamState:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = 0
        self.max_active = 0
        self.instances = 0
        self.started = [threading.Event(), threading.Event()]
        self.cancelled = [threading.Event(), threading.Event()]
        self.finished = [threading.Event(), threading.Event()]


class ControlledDuckAI:
    state = StreamState()

    def __init__(self):
        with self.state.lock:
            self.index = self.state.instances
            self.state.instances += 1

    def stream(self, *_args, **_kwargs):
        with self.state.lock:
            self.state.active += 1
            self.state.max_active = max(self.state.max_active, self.state.active)
        self.state.started[self.index].set()
        try:
            yield f"token-{self.index}"
            if self.index == 0:
                self.state.cancelled[self.index].wait(0.4)
            yield f"tail-{self.index}"
        finally:
            with self.state.lock:
                self.state.active -= 1
            self.state.finished[self.index].set()

    def cancel_active_stream(self):
        self.state.cancelled[self.index].set()


class StreamLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        ControlledDuckAI.state = StreamState()
        self.sem_patcher = patch.object(api, "_upstream_sem", asyncio.Semaphore(1))
        self.sem_patcher.start()
        self.addCleanup(self.sem_patcher.stop)
        self.cooldown_patcher = patch.object(api, "_cooldown_until", 0.0)
        self.cooldown_patcher.start()
        self.addCleanup(self.cooldown_patcher.stop)

    async def response(self):
        request = api.ChatCompletionRequest(
            model="fixture-model",
            messages=[api.ChatMessage(role="user", content="hello")],
            stream=True,
        )
        return await api.chat_completions(request, RawRequest(), "ok")

    async def test_client_disconnect_stops_upstream_without_emitting_completion(self):
        request = api.ChatCompletionRequest(
            model="fixture-model",
            messages=[api.ChatMessage(role="user", content="hello")],
            stream=True,
        )
        with patch.object(api, "DuckAI", ControlledDuckAI):
            response = await api.chat_completions(request, DisconnectedRequest(), "ok")
            chunks = [chunk async for chunk in response.body_iterator]

        self.assertEqual(chunks, [])
        self.assertTrue(ControlledDuckAI.state.cancelled[0].is_set())
        self.assertTrue(await asyncio.to_thread(ControlledDuckAI.state.finished[0].wait, 1))

    async def test_cancelled_consumer_stops_upstream_before_next_call_uses_semaphore(self):
        with patch.object(api, "DuckAI", ControlledDuckAI):
            first = await self.response()
            first_body = first.body_iterator
            first_chunk = await asyncio.wait_for(first_body.__anext__(), timeout=1)
            self.assertIn("token-0", first_chunk)
            self.assertTrue(await asyncio.to_thread(ControlledDuckAI.state.started[0].wait, 1))

            await first_body.aclose()
            second = await self.response()
            second_body = second.body_iterator
            second_chunk = await asyncio.wait_for(second_body.__anext__(), timeout=1)
            self.assertIn("token-1", second_chunk)
            self.assertEqual(ControlledDuckAI.state.max_active, 1)
            self.assertTrue(await asyncio.to_thread(ControlledDuckAI.state.finished[0].wait, 1))
            await second_body.aclose()
            self.assertTrue(await asyncio.to_thread(ControlledDuckAI.state.finished[1].wait, 1))

    async def test_normal_stream_keeps_terminal_sse_frames(self):
        class OneTokenDuckAI:
            def stream(self, *_args, **_kwargs):
                yield "hello"

            def cancel_active_stream(self):
                pass

        with patch.object(api, "DuckAI", OneTokenDuckAI):
            response = await self.response()
            chunks = [chunk async for chunk in response.body_iterator]

        output = "".join(chunks)
        self.assertIn('"finish_reason": "stop"', output)
        self.assertIn("data: [DONE]", output)

    async def test_cancelled_blocked_worker_keeps_slot_until_it_really_exits(self):
        release_worker = threading.Event()
        second_started = threading.Event()
        instances = 0

        class BlockedDuckAI:
            def __init__(self):
                nonlocal instances
                self.index = instances
                instances += 1

            def stream(self, *_args, **_kwargs):
                if self.index == 0:
                    yield "first"
                    release_worker.wait(2)
                    yield "discarded"
                else:
                    second_started.set()
                    yield "second"

            def cancel_active_stream(self):
                pass  # Simulate a socket read that cannot be interrupted.

        with patch.object(api, "DuckAI", BlockedDuckAI):
            first = await self.response()
            second_body = None
            pending = None
            try:
                self.assertIn("first", await first.body_iterator.__anext__())
                await first.body_iterator.aclose()
                second_body = (await self.response()).body_iterator
                pending = asyncio.create_task(second_body.__anext__())
                await asyncio.sleep(0.05)
                self.assertFalse(second_started.is_set())
                self.assertFalse(pending.done())
                self.assertEqual((await api.health())["status"], "ok")
                release_worker.set()
                self.assertIn("second", await asyncio.wait_for(pending, timeout=1))
            finally:
                release_worker.set()
                if pending is not None and not pending.done():
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
                await first.body_iterator.aclose()
                if second_body is not None:
                    await second_body.aclose()

    async def test_upstream_418_and_429_remain_distinct_and_set_cooldown(self):
        class FailingDuckAI:
            def __init__(self, status):
                self.status = status

            def stream(self, *_args, **_kwargs):
                raise api.DuckAIError("fixture upstream refusal", status=self.status)

            def cancel_active_stream(self):
                pass

        for status in (418, 429):
            with self.subTest(status=status), patch.object(api, "DuckAI", lambda: FailingDuckAI(status)):
                api._cooldown_until = 0.0
                response = await self.response()
                chunks = [chunk async for chunk in response.body_iterator]
                output = "".join(chunks)
                self.assertIn(f"Error {status}", output)
                self.assertNotIn("data: [DONE]", output)
                self.assertGreater(api._cooldown_until, time.time())

    async def test_cooldown_is_rechecked_after_waiting_for_upstream_slot(self):
        semaphore = asyncio.Semaphore(1)
        api._upstream_sem = semaphore
        await semaphore.acquire()

        class OneTokenDuckAI:
            def stream(self, *_args, **_kwargs):
                yield "hello"

            def cancel_active_stream(self):
                pass

        async def consume_first_chunk():
            with patch.object(api, "DuckAI", OneTokenDuckAI):
                response = await self.response()
                body = response.body_iterator
                try:
                    return await body.__anext__()
                finally:
                    await body.aclose()

        started = time.monotonic()
        with patch.object(api, "DuckAI", OneTokenDuckAI):
            pending = asyncio.create_task(consume_first_chunk())
            await asyncio.sleep(0.05)
            api._cooldown_until = time.time() + 0.15
            semaphore.release()
            await asyncio.wait_for(pending, timeout=1)
        self.assertGreaterEqual(time.monotonic() - started, 0.12)

    async def test_worker_sets_cooldown_before_releasing_slot_to_queued_request(self):
        class FailingAfterToken:
            def stream(self, *_args, **_kwargs):
                yield "first"
                raise api.DuckAIError("fixture refusal", status=429)

            def cancel_active_stream(self):
                pass

        with patch.object(api, "DuckAI", FailingAfterToken):
            response = await self.response()
            body = response.body_iterator
            try:
                self.assertIn("first", await body.__anext__())
                await asyncio.wait_for(api._upstream_sem.acquire(), timeout=1)
                try:
                    self.assertGreater(api._cooldown_until, time.time())
                finally:
                    api._upstream_sem.release()
            finally:
                await body.aclose()

    async def test_nonstream_cooldown_is_rechecked_after_waiting_for_slot(self):
        semaphore = asyncio.Semaphore(1)
        api._upstream_sem = semaphore
        await semaphore.acquire()
        called = threading.Event()

        def ask(*_args, **_kwargs):
            called.set()
            return "ok"

        started = time.monotonic()
        with patch.object(api.DuckAI, "ask", side_effect=ask):
            pending = asyncio.create_task(api._ask_serialized("hello", "fixture-model"))
            await asyncio.sleep(0.05)
            api._cooldown_until = time.time() + 0.15
            semaphore.release()
            await asyncio.wait_for(pending, timeout=1)
        self.assertGreaterEqual(time.monotonic() - started, 0.12)
        self.assertTrue(called.is_set())

    async def test_thread_enqueue_exits_when_bounded_queue_is_full_and_cancelled(self):
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue(maxsize=1)
        queue.put_nowait("already queued")
        stop_event = threading.Event()
        started = threading.Event()
        finished = threading.Event()
        outcome = {}

        def producer():
            started.set()
            try:
                outcome["result"] = api._put_stream_item(loop, queue, "blocked", stop_event)
            except Exception as error:
                outcome["error"] = error
            finally:
                finished.set()

        worker = threading.Thread(target=producer, daemon=True)
        worker.start()
        self.assertTrue(await asyncio.to_thread(started.wait, 1))
        await asyncio.sleep(0.05)
        stop_event.set()
        self.assertTrue(await asyncio.to_thread(finished.wait, 1))
        worker.join(timeout=0.1)
        self.assertNotIn("error", outcome)
        self.assertFalse(outcome.get("result"))
        self.assertEqual(queue.qsize(), 1)


class UpstreamResponseTests(unittest.TestCase):
    def test_cancel_and_generator_close_close_the_active_upstream_response(self):
        class Response:
            status_code = 200

            def __init__(self):
                self.closed = False
                self.interrupted = False
                self.raw = self

            def iter_lines(self):
                yield b'data: {"message":"hello"}'

            def close(self):
                self.closed = True

            def shutdown(self):
                self.interrupted = True

        response = Response()
        client = backend.DuckAI()
        with (
            patch.object(backend, "_CACHED_FE_VERSION", "fixture-version"),
            patch.object(backend, "_CACHED_JSA", "fixture-proof"),
            patch.object(backend, "_CACHED_TS", time.time()),
            patch.object(backend, "_CACHED_PROXY_TAG", client.proxy_tag),
            patch.object(client, "chat", return_value=response),
        ):
            events = client.chat_events("hello", retries=1)
            self.assertEqual(next(events)["message"], "hello")
            client.cancel_active_stream()
            self.assertTrue(response.interrupted)
            self.assertFalse(response.closed)
            events.close()
            self.assertTrue(response.closed)

    def test_cancel_keeps_health_responsive_and_blocked_read_respects_timeout(self):
        sent = threading.Event()
        allow_server_finish = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", "100")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                self.wfile.write(b"data: one\n")
                self.wfile.flush()
                sent.set()
                allow_server_finish.wait(3)
                try:
                    self.wfile.write(b"x" * 90)
                    self.wfile.flush()
                except OSError:
                    pass

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(allow_server_finish.set)

        client = backend.DuckAI(timeout=3)
        first_line = threading.Event()
        read_done = threading.Event()

        def read_response():
            response = client.s.get(f"http://127.0.0.1:{server.server_port}/", stream=True, timeout=(1, 2))
            client._set_active_response(response)
            try:
                lines = response.iter_lines(chunk_size=1)
                self.assertEqual(next(lines), b"data: one")
                first_line.set()
                next(lines)
            except Exception:
                pass
            finally:
                client._close_active_response(response)
                read_done.set()

        reader = threading.Thread(target=read_response, daemon=True)
        reader.start()
        self.assertTrue(sent.wait(1))
        self.assertTrue(first_line.wait(1))
        async def cancel_with_heartbeat():
            heartbeat = []

            async def check_health():
                await asyncio.sleep(0.05)
                self.assertEqual((await api.health())["status"], "ok")
                heartbeat.append(time.monotonic())

            # Let the reader block inside the next socket read first.
            await asyncio.sleep(0.05)
            started = time.monotonic()
            health_task = asyncio.create_task(check_health())
            client.cancel_active_stream()
            cancel_elapsed = time.monotonic() - started
            await health_task
            self.assertLess(cancel_elapsed, 0.5, "cancellation must not wait for the network read timeout")
            self.assertLess(heartbeat[0] - started, 0.5, "health checks must remain responsive during cancellation")

        asyncio.run(cancel_with_heartbeat())
        # On Windows shutdown(SHUT_RD) may leave an already-running recv
        # waiting for its read timeout. It must not block the event loop.
        finished_within_timeout = read_done.wait(2.5)
        if not finished_within_timeout:
            allow_server_finish.set()
            read_done.wait(3)
        self.assertTrue(finished_within_timeout, "the cancelled worker must close resources within its read timeout")
        reader.join(timeout=0.1)


if __name__ == "__main__":
    unittest.main()
