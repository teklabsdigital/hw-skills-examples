#!/usr/bin/env python3
"""build_preview.py - write sim/preview.html, one self-contained page (no
external libraries, fonts or network) that plays the frames dumped by
sim/dump_frames.c on the front LED positions read from the board file.

    python3 sim/build_preview.py led_positions.json frames.json preview_port.js preview.html
"""
import base64
import json
import sys

TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0d0f14">
<title>Blinky Xmas Star preview</title>
<style>
:root {
  --bg: #0d0f14; --panel: #161a22; --line: #2a3140; --text: #e6e8ee; --muted: #9aa3b5;
  --accent: #f2c14e; --board: #1b2a1f; --edge: #5f7f66; --btn: #222938; --btn-on: #3b4a66;
  /* Height of the star view: it follows the screen so every setting still
     fits on a phone without scrolling. Its width follows from the board's
     shape (--ar, set by the script). */
  --star-h: clamp(150px, calc(100vh - 380px), 600px);
}
@supports (height: 1svh) {
  :root { --star-h: clamp(150px, calc(100svh - 380px), 600px); }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 14px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
.top { display: flex; align-items: baseline; gap: 12px; max-width: 1200px; margin: 0 auto;
  padding: 8px 12px 4px; }
h1 { font-size: 18px; line-height: 24px; margin: 0; white-space: nowrap; }
.top p { display: none; margin: 0; min-width: 0; color: var(--muted); font-size: 13px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.app { max-width: 1200px; margin: 0 auto; padding: 4px 12px 16px; display: grid;
  grid-template-columns: minmax(0, 1fr); gap: 10px; }

/* star, with the button on its stem */
.stage { min-width: 0; }
.star { margin: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 4px; display: flex; flex-direction: column; align-items: center; }
.board { position: relative; width: min(100%, calc(var(--star-h) * var(--ar, .8)));
  -webkit-user-select: none; user-select: none; -webkit-touch-callout: none; }
canvas { display: block; width: 100%; height: auto; }
figcaption { color: var(--muted); font-size: 12px; line-height: 16px; text-align: center; padding: 2px 4px 0; }
/* The script sets --bx, --by (centre) and the size from the stem's width. */
#press { position: absolute; left: var(--bx, 50%); top: var(--by, 85%); width: 56px; height: 56px;
  transform: translate(-50%, -50%); padding: 0; border-radius: 50%;
  border: 3px solid var(--accent); background: radial-gradient(circle at 40% 35%, #3a3f4c, #1d212b);
  box-shadow: 0 2px 10px rgba(0, 0, 0, .5);
  color: var(--text); font: inherit; font-size: 14px; font-weight: 600; cursor: pointer;
  touch-action: none; -webkit-user-select: none; user-select: none; -webkit-touch-callout: none;
  -webkit-tap-highlight-color: transparent; }
#press.down { background: radial-gradient(circle at 50% 55%, #4b3d1a, #2a2414);
  transform: translate(-50%, -50%) scale(.96); }
.state { font-size: 12.5px; line-height: 17px; margin: 0 2px 6px; overflow-wrap: anywhere; }
.state div { margin: 0; }
.state span.k { color: var(--muted); }
.state b { color: var(--accent); font-weight: 600; }
#held { font-variant-numeric: tabular-nums; }

/* settings */
.controls { min-width: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 6px 8px 8px; }
.controls h2 { font-size: 11px; line-height: 14px; margin: 0 2px 4px; color: var(--muted); font-weight: 600;
  text-transform: uppercase; letter-spacing: .05em; }
.chips { display: flex; flex-wrap: wrap; gap: 5px; margin: 0 0 8px; }
.chip { min-height: 32px; min-width: 0; padding: 0 10px; border-radius: 16px; background: var(--btn);
  color: var(--text); border: 1px solid var(--line); font: inherit; font-size: 12.5px; line-height: 16px;
  cursor: pointer; touch-action: manipulation; -webkit-tap-highlight-color: transparent; }
.chip[aria-pressed="true"] { background: var(--btn-on); border-color: var(--accent); }
.chip .lbl { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chip .short { display: none; }
.opts { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; }
.opts .chip { padding: 0 14px; }
label.toggle { display: inline-flex; align-items: center; gap: 6px; min-height: 32px; font-size: 13px;
  cursor: pointer; }
label.toggle input { width: 18px; height: 18px; margin: 0; accent-color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* below the fold: event log and notes */
.more { min-width: 0; }
#log { margin: 0 0 10px; padding: 6px 10px; list-style: none; font-size: 12.5px; color: var(--muted);
  max-height: 132px; overflow: auto; background: var(--panel); border: 1px solid var(--line);
  border-radius: 10px; }
#log:empty { display: none; }
details.how { background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 0 12px; color: var(--muted); font-size: 13px; }
details.how summary { cursor: pointer; color: var(--text); font-weight: 600; padding: 8px 0; }
details.how p { margin: 0 0 8px; }
details.how[open] { padding-bottom: 4px; }

/* phones (portrait, or landscape with little height): chips in a grid of four, short names */
@media (max-width: 559px), (orientation: landscape) and (max-height: 520px) {
  .chips { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; margin-bottom: 6px; }
  #levels { display: flex; }
  #levels .chip { flex: 1 1 auto; }
  .chip { padding: 0 4px; font-size: 12px; }
  .chip.has-short .full { display: none; }
  .chip.has-short .short { display: inline; }
  .wide-only { display: none; }
}
@media (max-width: 349px) {
  :root { --star-h: clamp(140px, calc(100vh - 400px), 600px); }
  @supports (height: 1svh) { :root { --star-h: clamp(140px, calc(100svh - 400px), 600px); } }
  .chip { padding: 0 2px; font-size: 11px; }
  .opts { gap: 4px 8px; }
  .opts .chip { padding: 0 10px; }
  label.toggle { font-size: 12px; gap: 4px; }
}
/* tablets and desktops */
@media (min-width: 560px) {
  .top p { display: block; }
}
/* desktops, and phones in landscape: star and button left, settings right */
@media (min-width: 900px), (orientation: landscape) and (max-height: 520px) and (min-width: 560px) {
  :root { --star-h: clamp(170px, calc(100vh - 90px), 560px); }
  @supports (height: 1svh) { :root { --star-h: clamp(170px, calc(100svh - 90px), 560px); } }
  .app { grid-template-columns: auto minmax(0, 1fr); grid-template-rows: auto 1fr; align-items: start; }
  .stage { grid-column: 1; grid-row: 1 / span 2; }
  .controls { grid-column: 2; grid-row: 1; }
  .more { grid-column: 2; grid-row: 2; }
  .board { width: calc(var(--star-h) * var(--ar, .8)); }
}
</style>
</head>
<body>
<header class="top">
  <h1>Blinky Xmas Star</h1>
  <p>The firmware's own frames, played on the front LEDs where the board file places them.</p>
</header>
<main class="app">
  <section class="stage" aria-label="Star and button">
    <figure class="star">
      <div class="board">
        <canvas id="front" width="520" height="640" role="img"
          aria-label="Front face of the star, as seen from the front, LEDs 1 to 25"></canvas>
        <button id="press" aria-label="Star button: press, tap or hold">Press</button>
      </div>
      <figcaption>Front face, LEDs 1 to 25.<br>Tap: next pattern. Hold: brightness.</figcaption>
    </figure>
  </section>
  <section class="controls" aria-label="Settings">
    <div class="state" aria-label="Button state">
      <div><span class="k">Showing:</span> <b id="now"></b></div>
      <div><span class="k">Held:</span> <span id="held">-</span>
        <span class="k">&middot; Remembered:</span> <span id="saved"></span></div>
    </div>
    <h2 id="pattern-h">Pattern</h2>
    <div class="chips" id="patterns" role="group" aria-labelledby="pattern-h"></div>
    <h2 id="level-h">Brightness</h2>
    <div class="chips" id="levels" role="group" aria-labelledby="level-h"></div>
    <div class="opts">
      <button class="chip" id="play" aria-pressed="true">Pause</button>
      <label class="toggle"><input type="checkbox" id="capped"> <span>As capped<span class="wide-only"> (true brightness)</span></span></label>
      <label class="toggle"><input type="checkbox" id="numbers"> LED numbers</label>
    </div>
  </section>
  <section class="more">
    <ul id="log" aria-label="Button events, newest first"></ul>
    <details class="how">
      <summary>How this preview works</summary>
      <p>The firmware's own frames, played on the 50 LEDs where the board file places them;
      this page draws the 25 on the front.</p>
      <p>Front, as seen from the front (LEDs 1 to 25). The back face (LEDs 26 to 50, seen from
      behind) is not drawn: it mirrors the front. __BACKNOTE__</p>
      <p>Frames: computed by the real pattern and encoder C code (sim/dump_frames.c), 500 frames
      (10 s at 50 frames per second) per pattern and level, decoded from the encoded SPI bytes, so
      every value is after the 25 percent cap, 0 to 63. Each pattern loops after 10 s here; on the
      board it runs on without repeating.</p>
      <p>Display: values are scaled up by 255/63 so they can be seen; tick "As capped" to show
      them as sent (out of 255).</p>
      <p>Positions: hardware/blinky.kicad_pcb, chain order traced through the LED data nets
      (sim/extract_leds.py). Not simulated here: LED colour accuracy, diffusion, real timing.</p>
      <p>Button: tap (under 1 s): next pattern, on release. Hold: brightness steps once a
      second from 1 s. Hold 20 s: reset to pattern 1 at Max with three white blinks. From sleep,
      1 s wakes. The button runs a JavaScript port of button.c and app.c, checked tick by tick
      against the C code in __NSCEN__ scenarios by sim/check_port.py. Space bar works too.</p>
    </details>
  </section>
</main>
<script>
__PORT__
</script>
<script>
(function () {
  'use strict';
  var POS = __POS__;
  var DATA = __DATA__;
  var C = DATA.consts;
  var P = StarPort.make(C);
  var N = DATA.num_leds;
  var FR = DATA.frames;

  function b64(s) {
    var bin = atob(s);
    var out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) { out[i] = bin.charCodeAt(i); }
    return out;
  }
  var cache = {};
  function frames(p, l) {
    var k = p + '_' + l;
    if (!cache[k]) { cache[k] = b64(DATA.data[p][l]); }
    return cache[k];
  }
  var blinkOn = b64(DATA.blink_on);
  var dark = new Uint8Array(N * 3);

  /* ---- geometry ---- */
  var minx = Infinity, miny = Infinity, maxx = -Infinity, maxy = -Infinity;
  POS.outline.forEach(function (seg) {
    seg.forEach(function (p) {
      minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]);
      miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]);
    });
  });
  /* The stem (handle) under the star: the first stretch below the LEDs where
     a horizontal line crosses the outline exactly twice, for longer than the
     stem is wide. The Press button sits there, and the view is cut off a
     little below it so the star can use the whole width on a phone. */
  function crossings(y) {
    var xs = [];
    POS.outline.forEach(function (seg) {
      for (var i = 1; i < seg.length; i++) {
        var a = seg[i - 1], b = seg[i];
        if ((a[1] - y) * (b[1] - y) < 0) { xs.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])); }
      }
    });
    return xs.sort(function (p, q) { return p - q; });
  }
  var ledMaxY = -Infinity;
  POS.leds.forEach(function (led) { if (led.side === 'front') { ledMaxY = Math.max(ledMaxY, led.y); } });
  var stem = null;
  (function () {
    var start = null, L = 0, R = 0;
    for (var y = ledMaxY; y < maxy; y += 0.25) {
      var xs = crossings(y);
      if (xs.length === 2) {
        if (start === null) { start = y; L = xs[0]; R = xs[1]; }
        if (y - start >= 1.1 * (R - L)) { stem = { top: start, L: L, R: R }; return; }
      } else { start = null; }
    }
  }());
  var btn, vmaxy = maxy;
  if (stem) {
    var sw = stem.R - stem.L;
    btn = { x: (stem.L + stem.R) / 2, d: 0.9 * sw };
    btn.y = stem.top + 0.1 * sw + btn.d / 2;
    vmaxy = Math.min(maxy, btn.y + btn.d / 2 + 0.3 * sw);
  } else {
    btn = { x: (minx + maxx) / 2, d: 0.15 * (maxx - minx) };
    btn.y = maxy - btn.d;
  }
  var cv = document.getElementById('front');
  cv.width = 520;
  cv.height = Math.round(36 + (vmaxy - miny) * (cv.width - 36) / (maxx - minx));

  function view(canvas, mirror) {
    var ctx = canvas.getContext('2d');
    var W = canvas.width, H = canvas.height, m = 18;
    var s = Math.min((W - 2 * m) / (maxx - minx), (H - 2 * m) / (vmaxy - miny));
    var ox = (W - s * (maxx - minx)) / 2, oy = (H - s * (vmaxy - miny)) / 2;
    return {
      ctx: ctx, s: s, W: W, H: H,
      X: function (x) { return ox + s * (mirror ? (maxx - x) : (x - minx)); },
      Y: function (y) { return oy + s * (y - miny); }
    };
  }
  /* Only the front face is drawn (LEDs 1 to 25). */
  var views = [view(cv, false)];

  /* Place the Press button on the stem, sized to the stem but never under
     56 CSS px so it stays comfortable for a thumb. */
  var boardEl = cv.parentNode;
  var press = document.getElementById('press');
  boardEl.style.setProperty('--ar', String(cv.width / cv.height));
  press.style.setProperty('--bx', (100 * views[0].X(btn.x) / cv.width) + '%');
  press.style.setProperty('--by', (100 * views[0].Y(btn.y) / cv.height) + '%');
  function sizeButton() {
    var px = Math.max(56, Math.round(btn.d * views[0].s * cv.clientWidth / cv.width));
    press.style.width = px + 'px'; press.style.height = px + 'px';
    press.style.fontSize = Math.max(14, Math.min(20, Math.round(px / 5))) + 'px';
  }
  sizeButton();
  window.addEventListener('resize', sizeButton);

  /* ---- state ---- */
  var t0 = performance.now();
  function simNow() { return (1000 + Math.floor(performance.now() - t0)) >>> 0; }
  var star = P.init({ pattern: 0, level: C.BRIGHT_MAX }, simNow());
  var nextTick = simNow();
  var queue = [];
  var shown = dark;
  var playing = true;
  var downAt = -1;

  function levelName(l) { return DATA.levels[l]; }
  function describe(s) { return 'Pattern ' + (s.pattern + 1) + ' (' + DATA.patterns[s.pattern] + '), ' + levelName(s.level); }

  function tick(now) {
    while (queue.length && ((queue[0][0] - now) | 0) <= 0) {
      var e = queue.shift();
      P.edge(star, e[1], e[0]);
    }
    P.update(star, now);
    if (!playing && !star.blinkActive) { return; }
    var r = P.render(star, now);
    if (r.send) {
      if (r.blink === 1) { shown = blinkOn; }
      else if (r.blink === 2 || r.frameIndex < 0) { shown = dark; }
      else {
        var f = frames(star.cur.pattern, r.level);
        var i = r.frameIndex % FR;
        shown = f.subarray(i * N * 3, (i + 1) * N * 3);
      }
    }
    var sv = P.saveDue(star, now);
    if (sv) { P.saved(star, sv); }
  }

  /* ---- drawing ---- */
  function draw() {
    var capped = document.getElementById('capped').checked;
    var nums = document.getElementById('numbers').checked;
    var k = capped ? 1 : 255 / DATA.cap;
    views.forEach(function (v, side) {
      var c = v.ctx;
      /* LED numbers about 10 CSS px tall whatever size the canvas is shown at */
      var fontPx = Math.max(10, Math.min(24, Math.round(10 * v.W / (c.canvas.clientWidth || v.W))));
      c.globalCompositeOperation = 'source-over';
      c.fillStyle = '#161a22';
      c.fillRect(0, 0, v.W, v.H);
      c.beginPath();
      POS.outline.forEach(function (seg) {
        c.moveTo(v.X(seg[0][0]), v.Y(seg[0][1]));
        for (var i = 1; i < seg.length; i++) { c.lineTo(v.X(seg[i][0]), v.Y(seg[i][1])); }
      });
      c.strokeStyle = '#5f7f66'; c.lineWidth = 1.5; c.stroke();
      if (vmaxy < maxy) {
        /* the stem goes on below the view: fade it out */
        var fade = c.createLinearGradient(0, v.H - 48, 0, v.H);
        fade.addColorStop(0, 'rgba(22,26,34,0)'); fade.addColorStop(1, 'rgba(22,26,34,1)');
        c.fillStyle = fade; c.fillRect(0, v.H - 48, v.W, 48);
      }
      var body = 1.3 * v.s;
      POS.leds.forEach(function (led) {
        if ((led.side === 'front') !== (side === 0)) { return; }
        var x = v.X(led.x), y = v.Y(led.y), j = (led.chain - 1) * 3;
        c.fillStyle = '#2b2f38';
        c.fillRect(x - body, y - body, 2 * body, 2 * body);
        var r = Math.min(255, Math.round(shown[j] * k));
        var g = Math.min(255, Math.round(shown[j + 1] * k));
        var b = Math.min(255, Math.round(shown[j + 2] * k));
        if (r + g + b > 0) {
          c.globalCompositeOperation = 'lighter';
          var rad = 5.5 * v.s;
          var gr = c.createRadialGradient(x, y, 0, x, y, rad);
          gr.addColorStop(0, 'rgba(' + r + ',' + g + ',' + b + ',1)');
          gr.addColorStop(0.25, 'rgba(' + r + ',' + g + ',' + b + ',0.75)');
          gr.addColorStop(1, 'rgba(' + r + ',' + g + ',' + b + ',0)');
          c.fillStyle = gr;
          c.beginPath(); c.arc(x, y, rad, 0, 2 * Math.PI); c.fill();
          c.globalCompositeOperation = 'source-over';
        }
        if (nums) {
          c.fillStyle = '#e6e8ee'; c.font = fontPx + 'px sans-serif'; c.textAlign = 'center';
          c.fillText(String(led.chain), x, y - body - 3);
        }
      });
    });
  }

  /* ---- UI ---- */
  /* Shorter chip names for narrow phone screens; the full name stays in the
     accessible label, the tooltip and everywhere else on the page. */
  var SHORT = { 'Candlelight': 'Candle', 'Candy cane': 'Candy', 'Holly and berries': 'Holly',
                'Five-point carousel': 'Carousel', 'Classic bulbs': 'Bulbs', 'Gold shimmer': 'Shimmer',
                'Starry night': 'Stars', 'Marquee lights': 'Marquee', 'Rainbow ribbon': 'Rainbow',
                'Breathing star': 'Breathe', 'Snow globe': 'Globe', 'Sugar plum': 'Plum',
                'Jingle bells': 'Jingle', 'Star of Bethlehem': 'Bethlehem', 'Twin comets': 'Twins' };
  function chipLabel(b, full, short) {
    var lbl = document.createElement('span');
    lbl.className = 'lbl';
    var f = document.createElement('span');
    f.className = 'full'; f.textContent = full;
    lbl.appendChild(f);
    if (short && short !== full) {
      var s = document.createElement('span');
      s.className = 'short'; s.textContent = short;
      lbl.appendChild(s);
      b.classList.add('has-short');
    }
    b.appendChild(lbl);
  }
  var patRow = document.getElementById('patterns');
  DATA.patterns.forEach(function (name, i) {
    var b = document.createElement('button');
    b.className = 'chip';
    chipLabel(b, (i + 1) + ' ' + name, SHORT[name] ? (i + 1) + ' ' + SHORT[name] : '');
    b.title = 'Pattern ' + (i + 1) + ': ' + name;
    b.setAttribute('aria-label', 'Pattern ' + (i + 1) + ': ' + name);
    b.addEventListener('click', function () {
      star.cur.pattern = i; star.frame = 0; star.sleepFrameSent = false;
      star.lastChange = simNow();
    });
    patRow.appendChild(b);
  });
  var levRow = document.getElementById('levels');
  DATA.levels.forEach(function (name, i) {
    var b = document.createElement('button');
    b.className = 'chip';
    var pct = Math.round(100 * DATA.level_max[i] / 255) + '%';
    chipLabel(b, name + ' (' + pct + ')', name + ' ' + pct);
    b.addEventListener('click', function () { star.cur.level = i; star.lastChange = simNow(); });
    levRow.appendChild(b);
  });
  var playBtn = document.getElementById('play');
  playBtn.addEventListener('click', function () {
    playing = !playing;
    playBtn.textContent = playing ? 'Pause' : 'Play';
    playBtn.setAttribute('aria-pressed', playing ? 'true' : 'false');
  });

  function down() {
    if (downAt >= 0) { return; }
    downAt = simNow(); queue.push([downAt, true]); press.classList.add('down');
  }
  function up() {
    if (downAt < 0) { return; }
    queue.push([simNow(), false]); downAt = -1; press.classList.remove('down');
  }
  /* Touch: touch-action: none on the button stops the browser from turning a
     hold into a scroll (which would cancel the pointer); the pointer is
     captured so sliding off the button does not release it; the long-press
     menu and text selection are blocked. */
  press.addEventListener('pointerdown', function (e) {
    e.preventDefault();
    try { press.setPointerCapture(e.pointerId); } catch (err) { /* capture is optional */ }
    down();
  });
  press.addEventListener('pointerup', up);
  press.addEventListener('pointercancel', up);
  press.addEventListener('lostpointercapture', up);
  press.addEventListener('touchstart', function (e) { e.preventDefault(); }, { passive: false });
  press.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  press.addEventListener('selectstart', function (e) { e.preventDefault(); });
  window.addEventListener('keydown', function (e) { if (e.code === 'Space' && !e.repeat) { e.preventDefault(); down(); } });
  window.addEventListener('keyup', function (e) { if (e.code === 'Space') { e.preventDefault(); up(); } });
  /* A hold must not stay stuck down if the page loses focus mid-press. */
  window.addEventListener('blur', up);

  var logEl = document.getElementById('log');
  var logged = 0;
  function refreshText(now) {
    document.getElementById('held').textContent =
      downAt >= 0 ? (((now - downAt) >>> 0) / 1000).toFixed(1) + ' s' : '-';
    document.getElementById('now').textContent =
      star.blinkActive ? 'reset: white blinks at Low' : describe(star.cur);
    document.getElementById('saved').textContent = describe(star.saved);
    Array.prototype.forEach.call(patRow.children, function (b, i) {
      b.setAttribute('aria-pressed', i === star.cur.pattern ? 'true' : 'false');
    });
    Array.prototype.forEach.call(levRow.children, function (b, i) {
      b.setAttribute('aria-pressed', i === star.cur.level ? 'true' : 'false');
    });
    while (logged < star.events.length) {
      var e = star.events[logged++];
      var li = document.createElement('li');
      var what = e.kind === 'tap' ? 'tap: next pattern' :
                 e.kind === 'reset' ? 'held 20 s: reset' : 'held ' + e.step + ' s: step';
      li.textContent = what + ' → ' + describe(e);
      logEl.insertBefore(li, logEl.firstChild);
    }
  }

  function frame() {
    var now = simNow();
    if (((now - nextTick) | 0) > 2000) { nextTick = now; }
    while (((nextTick - now) | 0) <= 0) { tick(nextTick); nextTick = (nextTick + C.FRAME_PERIOD_MS) >>> 0; }
    draw();
    refreshText(now);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}());
</script>
</body>
</html>
"""


def back_note(data):
    """One sentence on how the back LEDs relate to the front ones, worked out
    from the frames themselves: a pattern 'turns the same way' when, in every
    frame at every level, back LED 25 + k gets exactly what front LED k gets."""
    n = data["num_leds"]
    half = n // 2
    own = []
    for p, name in enumerate(data["patterns"]):
        same = True
        for enc in data["data"][p]:
            raw = base64.b64decode(enc)
            for f in range(len(raw) // (n * 3)):
                fr = raw[f * n * 3:(f + 1) * n * 3]
                if fr[:half * 3] != fr[half * 3:]:
                    same = False
                    break
            if not same:
                break
        if not same:
            own.append(name)
    rule = (f"back LED {half} + k gets the same colour as front LED k, so the pattern turns "
            "the same way for a viewer on either side")
    if not own:
        return f"In every pattern, {rule}."
    names = ", ".join(own[:-1]) + (" and " if len(own) > 1 else "") + own[-1]
    total = len(data["patterns"])
    return (f"In {total - len(own)} of the {total} patterns, {rule}; {names} set the back "
            "LEDs separately, so there the back is not an exact copy of the front.")


def main():
    pos_path, frames_path, port_path, out_path = sys.argv[1:5]
    pos = json.load(open(pos_path, encoding="utf-8"))
    data = json.load(open(frames_path, encoding="utf-8"))
    nscen = len(data.get("scenarios", []))
    data.pop("scenarios", None)
    pos_small = {"leds": pos["leds"], "outline": pos["outline"]}
    html = (TEMPLATE.replace("__PORT__", open(port_path, encoding="utf-8").read())
            .replace("__POS__", json.dumps(pos_small, separators=(",", ":")))
            .replace("__DATA__", json.dumps(data, separators=(",", ":")))
            .replace("__NSCEN__", str(nscen))
            .replace("__BACKNOTE__", back_note(data)))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"build_preview: {out_path} ({len(html) / 1e6:.1f} MB, self-contained)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
