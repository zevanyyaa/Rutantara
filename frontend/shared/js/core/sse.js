// Klien SSE untuk gempa baru.
RT.sse = {
  source: null,
  start(onGempa, onBencana) {
    if (this.source) return;
    const base = RT.API_BASE.replace("/api/v1", "");
    this.source = new EventSource(base + "/api/v1/stream");
    this.source.addEventListener("gempa.baru", (e) => {
      try { onGempa && onGempa(JSON.parse(e.data)); } catch (err) {}
    });
    this.source.addEventListener("gempa.update", (e) => {
      try { onGempa && onGempa(JSON.parse(e.data), true); } catch (err) {}
    });
    this.source.addEventListener("bencana.level", (e) => {
      try { onBencana && onBencana(JSON.parse(e.data)); } catch (err) {}
    });
    this.source.onerror = () => { /* EventSource auto-reconnect */ };
  },
  stop() { if (this.source) { this.source.close(); this.source = null; } },
};

// Klien WebSocket notifikasi.
RT.notif = {
  ws: null,
  start(onMessage) {
    if (!RT.store.access) return;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const host = location.host;
    const url = `${proto}://${host}/ws/notif?token=${encodeURIComponent(RT.store.access)}`;
    try {
      this.ws = new WebSocket(url);
      this.ws.onmessage = (ev) => { try { onMessage(JSON.parse(ev.data)); } catch (e) {} };
      this.ws.onclose = () => setTimeout(() => this.start(onMessage), 5000);
    } catch (e) {}
  },
};
