// KickMemeScreen events: Kick → this Worker → the streamer's app.
//
// Kick no longer sends follows (and subs) on the public chat connection. Its official API sends them
// as webhooks instead, and an app's own key may subscribe to the events of any channel by its user id,
// so streamers never have to log in. Kick posts each event to /kick/webhook; the Worker checks Kick's
// signature and passes the event to the channel's Hub (a Durable Object), which sends it right away to
// every app copy listening on that channel over a WebSocket (/watch?b=<broadcaster user id>).
//
// Only public events are passed on (who followed, subscribed or gifted subs); nothing is stored
// except which channels have been subscribed, and when.

const EVENTS = ["channel.followed", "channel.subscription.new", "channel.subscription.renewal", "channel.subscription.gifts"];
// KICK_API / KICK_ID can point to a fake Kick for tests
const api = (env) => env.KICK_API || "https://api.kick.com/public/v1";
const idHost = (env) => env.KICK_ID || "https://id.kick.com";
const RESUBSCRIBE_MS = 12 * 3600 * 1000;      // check a channel's subscriptions again after this long

let appToken = null, appTokenUntil = 0, publicKey = null, publicKeyAt = 0;

async function token(env) {
  if (appToken && Date.now() < appTokenUntil) return appToken;
  const r = await fetch(idHost(env) + "/oauth/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "client_credentials", client_id: env.KICK_CLIENT_ID, client_secret: env.KICK_CLIENT_SECRET }),
  });
  if (!r.ok) throw new Error("token " + r.status + " " + (await r.text()).slice(0, 200));
  const j = await r.json();
  appToken = j.access_token;
  appTokenUntil = Date.now() + Math.max(60, (j.expires_in || 3600) - 300) * 1000;
  return appToken;
}

async function kick(env, method, path, body) {
  const r = await fetch(api(env) + path, {
    method,
    headers: { Authorization: "Bearer " + (await token(env)), "Content-Type": "application/json", Accept: "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await r.text();
  if (!r.ok) throw new Error(path + " " + r.status + " " + text.slice(0, 300));
  return text ? JSON.parse(text) : {};
}

// subscribes the app to the channel's events that are not subscribed yet
async function ensureSubscribed(env, b) {
  const have = await kick(env, "GET", "/events/subscriptions?broadcaster_user_id=" + b);
  const names = new Set((have.data || []).filter(s => String(s.broadcaster_user_id) === String(b)).map(s => s.event));
  const missing = EVENTS.filter(e => !names.has(e));
  if (missing.length) {
    const r = await kick(env, "POST", "/events/subscriptions", {
      broadcaster_user_id: Number(b), method: "webhook", events: missing.map(name => ({ name, version: 1 })),
    });
    const errs = (r.data || []).filter(x => x.error).map(x => x.name + ": " + x.error);
    if (errs.length) throw new Error(errs.join("; "));
  }
  return missing;
}

async function kickKey(env) {
  if (publicKey && Date.now() - publicKeyAt < 3600 * 1000) return publicKey;
  const r = await fetch(api(env) + "/public-key");
  const j = await r.json();
  const pem = (j.data && j.data.public_key) || j.public_key || "";
  const der = Uint8Array.from(atob(pem.replace(/-----[^-]+-----|\s/g, "")), c => c.charCodeAt(0));
  publicKey = await crypto.subtle.importKey("spki", der, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  publicKeyAt = Date.now();
  return publicKey;
}

async function verified(req, body, env) {
  const id = req.headers.get("Kick-Event-Message-Id"), ts = req.headers.get("Kick-Event-Message-Timestamp");
  const sig = req.headers.get("Kick-Event-Signature");
  if (!id || !ts || !sig) return false;
  const data = new TextEncoder().encode(id + "." + ts + "." + body);
  const raw = Uint8Array.from(atob(sig), c => c.charCodeAt(0));
  try {
    if (await crypto.subtle.verify("RSASSA-PKCS1-v1_5", await kickKey(env), raw, data)) return true;
    publicKeyAt = 0;      // the key may have been rotated: try once more with a fresh one
    return await crypto.subtle.verify("RSASSA-PKCS1-v1_5", await kickKey(env), raw, data);
  } catch {
    return false;
  }
}

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*" } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === "/kick/webhook" && req.method === "POST") {
      const body = await req.text();
      if (!(await verified(req, body, env))) return json({ error: "bad signature" }, 401);
      let d;
      try { d = JSON.parse(body); } catch { return json({ ok: true }); }
      const b = d && d.broadcaster && d.broadcaster.user_id;
      if (b) {
        const hub = env.HUB.get(env.HUB.idFromName(String(b)));
        await hub.fetch("https://hub/event", {
          method: "POST",
          body: JSON.stringify({ id: req.headers.get("Kick-Event-Message-Id"), type: req.headers.get("Kick-Event-Type"), data: d }),
        });
      }
      return json({ ok: true });
    }
    if (url.pathname === "/watch") {
      const b = url.searchParams.get("b") || "";
      if (!/^\d{1,15}$/.test(b)) return json({ error: "bad channel" }, 400);
      if (req.headers.get("Upgrade") !== "websocket") return json({ error: "websocket only" }, 426);
      return env.HUB.get(env.HUB.idFromName(b)).fetch(req);
    }
    // "Connect with Kick" (only for channel-point memes): the app makes the PKCE pair and opens /auth/start;
    // Kick sends the browser back to /callback, which hands the code to the app on this PC (localhost:<port>);
    // the app trades it here (/auth/token), because only this server knows the app's client secret.
    if (url.pathname === "/auth/start") {
      const st = url.searchParams.get("state") || "", ch = url.searchParams.get("challenge") || "";
      if (!/^\d{2,5}\.[\w-]{16,64}$/.test(st) || !/^[\w-]{43,128}$/.test(ch)) return json({ error: "bad request" }, 400);
      const q = new URLSearchParams({ response_type: "code", client_id: env.KICK_CLIENT_ID, redirect_uri: url.origin + "/callback",
        scope: "user:read channel:rewards:read channel:rewards:write events:subscribe", code_challenge: ch, code_challenge_method: "S256", state: st });
      return Response.redirect(idHost(env) + "/oauth/authorize?" + q, 302);
    }
    if (url.pathname === "/callback") {
      const st = url.searchParams.get("state") || "", m = st.match(/^(\d{2,5})\.[\w-]{16,64}$/);
      if (!m) return new Response("KickMemeScreen: nothing to do here.", { headers: { "Content-Type": "text/plain" } });
      const q = new URLSearchParams({ state: st, code: url.searchParams.get("code") || "", error: url.searchParams.get("error") || "" });
      return Response.redirect(`http://localhost:${m[1]}/kick/auth?` + q, 302);
    }
    if (url.pathname === "/auth/token" && req.method === "POST") {
      const b = await req.json().catch(() => ({}));
      const f = { client_id: env.KICK_CLIENT_ID, client_secret: env.KICK_CLIENT_SECRET };
      if (b.refresh_token) Object.assign(f, { grant_type: "refresh_token", refresh_token: String(b.refresh_token) });
      else Object.assign(f, { grant_type: "authorization_code", code: String(b.code || ""), code_verifier: String(b.verifier || ""), redirect_uri: url.origin + "/callback" });
      const r = await fetch(idHost(env) + "/oauth/token", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams(f) });
      return new Response(await r.text(), { status: r.status, headers: { "Content-Type": "application/json" } });
    }
    if (url.pathname === "/") return json({ ok: true, app: "KickMemeScreen events" });
    return json({ error: "not found" }, 404);
  },
};

// one per channel: the app copies listening to it, and when its Kick subscriptions were last checked
export class Hub {
  constructor(state, env) {
    this.state = state;
    this.env = env;
    state.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));
  }

  async fetch(req) {
    const url = new URL(req.url);
    if (url.pathname === "/event") {
      const ev = await req.json();
      const seen = (await this.state.storage.get("seen")) || [];
      if (ev.id && seen.includes(ev.id)) return new Response("dup");     // Kick retries: send each event once
      await this.state.storage.put("seen", [...seen, ev.id].slice(-200));
      const msg = JSON.stringify({ type: ev.type, data: ev.data });
      for (const ws of this.state.getWebSockets()) {
        try { ws.send(msg); } catch {}
      }
      return new Response("ok");
    }
    const b = url.searchParams.get("b");
    const pair = new WebSocketPair();
    this.state.acceptWebSocket(pair[1]);
    let status = { type: "ready" };
    const last = (await this.state.storage.get("subscribedAt")) || 0;
    if (Date.now() - last > RESUBSCRIBE_MS) {
      try {
        const added = await ensureSubscribed(this.env, b);
        await this.state.storage.put("subscribedAt", Date.now());
        status.added = added;
      } catch (e) {
        status = { type: "error", error: String(e.message || e).slice(0, 300) };
      }
    }
    pair[1].send(JSON.stringify(status));
    return new Response(null, { status: 101, webSocket: pair[0] });
  }

  webSocketMessage() {}
  webSocketClose(ws, code) { try { ws.close(code, "bye"); } catch {} }
  webSocketError() {}
}
