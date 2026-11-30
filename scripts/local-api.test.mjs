import assert from "node:assert/strict";
import http from "node:http";
import { once } from "node:events";
import test from "node:test";
import { localApiBase, LocalApiPoller } from "../src/lib/local-api.ts";

async function fixture(t, handler) {
  const server = http.createServer(handler);
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => { server.closeAllConnections(); server.close(); });
  return `http://127.0.0.1:${server.address().port}`;
}

test("local API clients connect through loopback for wildcard binds", () => {
  assert.equal(localApiBase("0.0.0.0", 8765), "http://127.0.0.1:8765");
  assert.equal(localApiBase("127.0.0.1", 9000), "http://127.0.0.1:9000");
  assert.equal(localApiBase("::", 8765), "http://[::1]:8765");
  assert.equal(localApiBase("localhost", 8765), "http://localhost:8765");
});

test("health results arrive while model polling is still pending", async (t) => {
  const base = await fixture(t, (req, res) => {
    const send = () => res.end(JSON.stringify({ path: req.url }));
    if (req.url === "/v1/models") setTimeout(send, 100);
    else send();
  });
  const poller = new LocalApiPoller();
  t.after(() => poller.cancel());
  poller.setBase(base);
  const received = [];
  const models = poller.poll("/v1/models", () => received.push("models"));
  await poller.poll("/health", () => received.push("health"));
  assert.deepEqual(received, ["health"]);
  await models;
  assert.deepEqual(received, ["health", "models"]);
});

test("overlapping polls for the same endpoint share the active request", async (t) => {
  let requests = 0;
  const base = await fixture(t, (req, res) => {
    requests++;
    setTimeout(() => res.end('{"status":"ok"}'), 30);
  });
  const poller = new LocalApiPoller();
  t.after(() => poller.cancel());
  poller.setBase(base);
  const received = [];
  await Promise.all(Array.from({ length: 4 }, () => poller.poll("/health", data => received.push(data.status))));
  assert.equal(requests, 1);
  assert.deepEqual(received, ["ok"]);
});

test("a late JSON body from an old port cannot replace current data", async (t) => {
  let resolveOld;
  let bodyStarted;
  const started = new Promise(resolve => { bodyStarted = resolve; });
  const oldBody = new Promise(resolve => { resolveOld = resolve; });
  t.mock.method(globalThis, "fetch", async (url) => {
    const response = new Response('{"port":"new"}');
    if (String(url).includes(":8765/")) {
      response.json = () => { bodyStarted(); return oldBody; };
    }
    return response;
  });
  const poller = new LocalApiPoller();
  t.after(() => poller.cancel());
  const received = [];
  poller.setBase("http://127.0.0.1:8765");
  const old = poller.poll("/health", value => received.push(value.port));
  await started;
  poller.setBase("http://127.0.0.1:9000");
  await poller.poll("/health", value => received.push(value.port));
  resolveOld({ port: "old" });
  await old;
  assert.deepEqual(received, ["new"]);
});

test("a stalled endpoint times out without publishing a stale success", async (t) => {
  const base = await fixture(t, (req, res) => {
    setTimeout(() => res.end('{"status":"late"}'), 800).unref();
  });
  const poller = new LocalApiPoller(30);
  t.after(() => poller.cancel());
  poller.setBase(base);
  const received = [];
  const errors = [];
  const start = performance.now();
  await poller.poll("/health", data => received.push(data), error => errors.push(error));
  assert.ok(performance.now() - start < 500, "a stalled request must be bounded");
  assert.deepEqual(received, []);
  assert.equal(errors.length, 1);
});

test("cancel discards an in-flight response", async (t) => {
  const base = await fixture(t, (req, res) => {
    setTimeout(() => res.end('{"status":"late"}'), 50);
  });
  const poller = new LocalApiPoller();
  poller.setBase(base);
  const received = [];
  const pending = poller.poll("/health", data => received.push(data));
  poller.cancel();
  await pending;
  assert.deepEqual(received, []);
});
