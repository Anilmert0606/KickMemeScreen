// KickMemeScreen: the public list of streamers who chose "show my channel in the list" in the app.
// A Cloudflare Worker with one KV namespace bound as LIST. It stores only platform + channel name.
const PLATS = ["kick", "twitch", "youtube"];
const NAME = /^[A-Za-z0-9_.-]{2,40}$/;
const DAY = 86400000, KEEP = 30 * DAY;        // a channel stays listed 30 days after the app was last opened
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
               "Access-Control-Allow-Headers": "Content-Type" };
const json = (o, status = 200, extra = {}) =>
  new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", ...CORS, ...extra } });

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });

    if (req.method === "GET" && url.pathname === "/list") {
      const cache = caches.default, hit = await cache.match(req);
      if (hit) return hit;
      const out = [], now = Date.now();
      let cursor;
      do {
        const r = await env.LIST.list({ cursor });
        for (const k of r.keys) {
          const m = k.metadata || {};
          if (now - (m.at || 0) < KEEP) out.push({ platform: k.name.split(":")[0], channel: m.name || k.name.split(":")[1] });
        }
        cursor = r.list_complete ? null : r.cursor;
      } while (cursor);
      const res = json({ streamers: out }, 200, { "Cache-Control": "public, max-age=300" });
      ctx.waitUntil(cache.put(req, res.clone()));
      return res;
    }

    if (req.method === "POST" && (url.pathname === "/join" || url.pathname === "/leave")) {
      let b;
      try { b = await req.json(); } catch { return json({ error: "bad json" }, 400); }
      const platform = String(b.platform || "").toLowerCase();
      const name = String(b.channel || "").trim().replace(/^@/, "");
      const id = String(b.id || "");
      if (!PLATS.includes(platform) || !NAME.test(name) || !/^[a-f0-9]{32}$/.test(id)) return json({ error: "bad input" }, 400);
      const key = platform + ":" + name.toLowerCase();
      const old = await env.LIST.getWithMetadata(key);
      // a channel belongs to the copy of the app that added it, so nobody else can remove or take it over
      if (old.value && old.value !== id && Date.now() - ((old.metadata || {}).at || 0) < KEEP) return json({ error: "taken" }, 409);
      if (url.pathname === "/leave") { if (old.value) await env.LIST.delete(key); return json({ ok: true }); }
      await env.LIST.put(key, id, { metadata: { name, at: Date.now() } });
      return json({ ok: true });
    }
    return json({ error: "not found" }, 404);
  },
};
