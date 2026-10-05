"""Telegram Mini App page of the human check: drag the puck around the defender into the goal.

The page only records the finger movement; all judging happens on the server
(game/antibot.judge), and the request is signed by Telegram (initData).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

PAGE = r"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>FACEOFF · проверка</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
html,body{margin:0;height:100%;background:#0b0b0c;color:#f5f5f7;font:16px -apple-system,Segoe UI,Roboto,sans-serif;overflow:hidden;touch-action:none;user-select:none}
#top{padding:16px 16px 8px;text-align:center}#top b{font-size:20px;letter-spacing:.02em}
#hint{color:#a1a1a6;font-size:14px;margin-top:6px}
#wrap{display:flex;justify-content:center}canvas{border-radius:22px;background:#0f1c2a;touch-action:none}
#msg{text-align:center;padding:12px 16px;min-height:22px;color:#8fd3ff}
</style></head><body>
<div id="top"><b>Проведи шайбу в ворота</b><div id="hint">Обведи защитника — сквозь него нельзя</div></div>
<div id="wrap"><canvas id="c"></canvas></div><div id="msg"></div>
<script>
const tg = window.Telegram && Telegram.WebApp; if (tg) { tg.ready(); tg.expand(); }
const TOKEN = new URLSearchParams(location.search).get("t") || "";
const P = __PARAMS__;
const cv = document.getElementById("c"), cx = cv.getContext("2d"), msg = document.getElementById("msg");
let W, H, dpr = window.devicePixelRatio || 1;
function size(){ const w = Math.min(window.innerWidth - 32, 420); W = w; H = w * P.aspect;
  const maxH = window.innerHeight - 150; if (H > maxH) { H = maxH; W = H / P.aspect; }
  cv.style.width = W + "px"; cv.style.height = H + "px"; cv.width = W * dpr; cv.height = H * dpr; draw(); }
const X = v => v * W, Y = v => v * H;
let path = [], dragging = false, busy = false, puck = P.puck.slice();
function draw(){
  cx.setTransform(dpr,0,0,dpr,0,0); cx.clearRect(0,0,W,H);
  cx.strokeStyle = "rgba(143,211,255,.18)"; cx.lineWidth = 2;
  cx.beginPath(); cx.moveTo(0,H/2); cx.lineTo(W,H/2); cx.stroke();
  cx.beginPath(); cx.arc(W/2,H/2,W*.16,0,7); cx.stroke();
  const gw = W*.26, gh = W*.12, gx = X(P.goal[0]), gy = Y(P.goal[1]);
  cx.fillStyle = "rgba(143,211,255,.12)"; cx.strokeStyle = "#8fd3ff"; cx.lineWidth = 4;
  cx.fillRect(gx-gw/2, gy-gh/2, gw, gh); cx.strokeRect(gx-gw/2, gy-gh/2, gw, gh);
  const r = P.r * W, dx = X(P.defender[0]), dy = Y(P.defender[1]);
  cx.fillStyle = "#ff453a"; cx.beginPath(); cx.arc(dx,dy,r,0,7); cx.fill();
  cx.fillStyle = "#0b0b0c"; cx.font = "bold " + Math.round(r*.9) + "px sans-serif"; cx.textAlign="center"; cx.textBaseline="middle"; cx.fillText("D", dx, dy);
  if (path.length > 1) { cx.strokeStyle = "rgba(245,245,247,.35)"; cx.lineWidth = 3; cx.beginPath();
    cx.moveTo(X(path[0][0]), Y(path[0][1])); for (const p of path) cx.lineTo(X(p[0]), Y(p[1])); cx.stroke(); }
  cx.fillStyle = "#f5f5f7"; cx.beginPath(); cx.arc(X(puck[0]), Y(puck[1]), W*.045, 0, 7); cx.fill();
}
function pos(e){ const b = cv.getBoundingClientRect(); return [(e.clientX-b.left)/W, (e.clientY-b.top)/H]; }
cv.addEventListener("pointerdown", e => { if (busy) return; const p = pos(e);
  if (Math.hypot(p[0]-P.puck[0], (p[1]-P.puck[1])*P.aspect) > .12) { msg.textContent = "Начни с шайбы внизу"; return; }
  dragging = true; cv.setPointerCapture(e.pointerId); path = [[p[0], p[1], performance.now()]]; puck = p; msg.textContent = ""; draw(); });
cv.addEventListener("pointermove", e => { if (!dragging) return;
  const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
  for (const ev of evs) { const p = pos(ev); path.push([p[0], p[1], ev.timeStamp || performance.now()]); puck = p; } draw(); });
cv.addEventListener("pointerup", async e => { if (!dragging) return; dragging = false; busy = true;
  const t0 = path[0][2]; const pts = path.map(p => [+p[0].toFixed(4), +p[1].toFixed(4), Math.round(p[2]-t0)]);
  msg.textContent = "Проверяем…";
  try {
    const r = await fetch("/api/check", {method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({token: TOKEN, initData: tg ? tg.initData : "", points: pts})});
    const d = await r.json(); msg.textContent = d.message || "";
    if (d.ok) { if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred("success"); setTimeout(() => tg && tg.close(), 1200); }
    else { if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred("error"); path = []; puck = P.puck.slice(); busy = false; draw(); }
  } catch (err) { msg.textContent = "Нет связи, попробуй ещё раз"; busy = false; path = []; puck = P.puck.slice(); draw(); }
});
window.addEventListener("resize", size); size();
</script></body></html>"""


def render(params: dict) -> str:
    return PAGE.replace("__PARAMS__", json.dumps(params))


def telegram_user_id(init_data: str, bot_token: str, max_age: int = 86400) -> int | None:
    """Verify Telegram Mini App initData (HMAC with the bot token). Returns the user id."""
    if not init_data or not bot_token:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    given = pairs.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, given):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            return None
        return int(json.loads(pairs["user"])["id"])
    except (KeyError, ValueError, TypeError):
        return None
