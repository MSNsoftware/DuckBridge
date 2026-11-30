export function localApiBase(host: string, port: number): string {
  let hostname = host.trim().replace(/^\[|\]$/g, "") || "127.0.0.1";
  if (hostname === "0.0.0.0") hostname = "127.0.0.1";
  if (hostname === "::") hostname = "::1";
  return `http://${hostname.includes(":") ? `[${hostname}]` : hostname}:${port}`;
}

export class LocalApiPoller {
  private base = "";
  private generation = 0;
  private pending = new Map<string, AbortController>();
  private timeoutMs: number;

  constructor(timeoutMs = 3000) {
    this.timeoutMs = timeoutMs;
  }

  setBase(base: string) {
    if (base !== this.base) this.cancel();
    this.base = base;
  }

  cancel() {
    this.generation++;
    for (const controller of this.pending.values()) controller.abort();
    this.pending.clear();
  }

  async poll<T>(path: string, apply: (data: T) => void, onError?: (error: unknown) => void): Promise<void> {
    if (this.pending.has(path)) return;
    const controller = new AbortController();
    const generation = this.generation;
    this.pending.set(path, controller);
    const isCurrent = () => generation === this.generation && this.pending.get(path) === controller;
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const response = await fetch(`${this.base}${path}`, { signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (isCurrent() && !controller.signal.aborted) apply(data);
    } catch (error) {
      if (isCurrent()) onError?.(error);
    } finally {
      clearTimeout(timer);
      if (isCurrent()) this.pending.delete(path);
    }
  }
}
