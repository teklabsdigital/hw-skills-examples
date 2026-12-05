/*
 * preview_port.js - a line-by-line JavaScript port of the button and app
 * logic in c/src/portable/button.c and c/src/portable/app.c, for the visual
 * previewer's fake button. No DOM, no libraries.
 *
 * It is checked against the C code itself: sim/dump_frames.c runs the real
 * app.c through a set of button scenarios and records what happens on each
 * 20 ms tick; sim/check_port.py runs this port through the same scenarios
 * (with osascript's JavaScript engine) and compares the two tick by tick.
 * If button.c or app.c changes, `make preview` fails until this file is
 * brought back in line.
 *
 * Times are milliseconds held as unsigned 32-bit values, as in the C.
 */
var StarPort = (function () {
  'use strict';

  function make(C) {
    function u32(x) { return x >>> 0; }
    function i32(x) { return x | 0; }
    var NONE = { kind: 'none', step: 0 };

    /* ---- button.c ---- */
    function heldMs(b, t) {
      var held = u32(t - b.tDown);
      return i32(held) < 0 ? 0 : held;
    }
    function buttonInit() {
      return { down: false, resetFired: false, steps: 0, tDown: 0 };
    }
    function buttonPress(b, t) {
      b.down = true;
      b.resetFired = false;
      b.steps = 0;
      b.tDown = u32(t);
    }
    function buttonRelease(b, t) {
      if (!b.down) { return NONE; }
      b.down = false;
      var held = heldMs(b, t);
      if (!b.resetFired && b.steps === 0 && held < C.HOLD_STEP_MS) {
        return { kind: 'tap', step: 0 };
      }
      return NONE;
    }
    function buttonPoll(b, now) {
      if (!b.down || b.resetFired) { return NONE; }
      var held = heldMs(b, now);
      if (held >= C.HOLD_RESET_MS) {
        b.resetFired = true;
        return { kind: 'reset', step: 0 };
      }
      var next = b.steps + 1;
      if (held >= next * C.HOLD_STEP_MS) {
        b.steps = next & 0xFF;
        return { kind: 'step', step: next & 0xFF };
      }
      return NONE;
    }

    /* ---- app.c ---- */
    function settingsDefault() { return { pattern: 0, level: C.BRIGHT_MAX }; }
    function setPattern(a, p) {
      a.cur.pattern = p;
      a.frame = 0;                     /* pattern_start(): frame count 0 */
      a.sleepFrameSent = false;
    }
    function init(loaded, now) {
      if (loaded.pattern >= C.PATTERN_COUNT || loaded.level >= C.BRIGHT_COUNT) {
        loaded = settingsDefault();
      }
      var a = {
        cur: { pattern: loaded.pattern, level: loaded.level },
        saved: { pattern: loaded.pattern, level: loaded.level },
        lastChange: u32(now), forceSave: false, holdFromSleep: false,
        sleepFrameSent: false, blinkActive: false, blinkStart: 0,
        btn: buttonInit(), frame: 0, events: []
      };
      setPattern(a, loaded.pattern);
      return a;
    }
    function handleEvent(a, e, t) {
      if (e.kind === 'tap') {
        setPattern(a, (a.cur.pattern + 1) % C.PATTERN_COUNT);
        a.lastChange = u32(t);
      } else if (e.kind === 'step') {
        if (a.holdFromSleep && e.step === 1) {
          setPattern(a, 0);
        } else {
          a.cur.level = (a.cur.level + 1) % C.BRIGHT_COUNT;
        }
        a.lastChange = u32(t);
      } else if (e.kind === 'reset') {
        a.cur = settingsDefault();
        setPattern(a, 0);
        a.forceSave = true;
        a.lastChange = u32(t);
        a.blinkActive = true;
        a.blinkStart = u32(t);
      }
      if (e.kind !== 'none') {
        a.events.push({ t: u32(t), kind: e.kind, step: e.step,
                        pattern: a.cur.pattern, level: a.cur.level });
      }
    }
    function update(a, now) {
      for (;;) {
        var e = buttonPoll(a.btn, now);
        if (e.kind === 'none') { break; }
        if (e.kind === 'reset') {
          handleEvent(a, e, u32(a.btn.tDown + C.HOLD_RESET_MS));
        } else {
          handleEvent(a, e, u32(a.btn.tDown + e.step * C.HOLD_STEP_MS));
        }
      }
      if (a.blinkActive &&
          u32(now - a.blinkStart) >= C.BLINK_COUNT * C.BLINK_PERIOD_MS) {
        a.blinkActive = false;
      }
    }
    function edge(a, pressed, t) {
      update(a, t);
      if (pressed) {
        a.holdFromSleep = (a.cur.pattern === C.PATTERN_SLEEP);
        buttonPress(a.btn, t);
      } else {
        handleEvent(a, buttonRelease(a.btn, t), t);
      }
    }
    /* Returns what app_render() would send: send (false: nothing this
     * frame), level, blink (0 none, 1 white on, 2 off), frameIndex (the
     * pattern frame shown). */
    function render(a, now) {
      if (a.blinkActive) {
        var phase = u32(now - a.blinkStart) % C.BLINK_PERIOD_MS;
        return { send: true, level: C.BRIGHT_LOW, blink: phase < C.BLINK_ON_MS ? 1 : 2,
                 frameIndex: -1 };
      }
      if (a.cur.pattern === C.PATTERN_SLEEP) {
        if (a.sleepFrameSent) {
          return { send: false, level: a.cur.level, blink: 0, frameIndex: -1 };
        }
        a.frame += 1;
        a.sleepFrameSent = true;
        return { send: true, level: a.cur.level, blink: 0, frameIndex: -1 };
      }
      var f = a.frame;
      a.frame += 1;
      return { send: true, level: a.cur.level, blink: 0, frameIndex: f };
    }
    function saveDue(a, now) {
      if (a.forceSave) { return { pattern: a.cur.pattern, level: a.cur.level }; }
      if (a.cur.pattern === a.saved.pattern && a.cur.level === a.saved.level) { return null; }
      if (u32(now - a.lastChange) < C.SAVE_SETTLE_MS) { return null; }
      return { pattern: a.cur.pattern, level: a.cur.level };
    }
    function saved(a, s) {
      a.saved = { pattern: s.pattern, level: s.level };
      a.forceSave = false;
    }

    /* The scenario runner used by check_port.py: the same tick loop and
     * the same recording rule as scenario() in dump_frames.c. */
    function runScenario(sc) {
      var a = init({ pattern: sc.start[0], level: sc.start[1] }, sc.t0);
      var edges = sc.edges;
      var k = 0;
      var trace = [];
      var pp = -1, pl = -1, pb = -1, pf = 0, plev = -1, pd = -1;
      for (var tick = 0; tick < sc.ticks; tick++) {
        var now = u32(sc.t0 + tick * C.FRAME_PERIOD_MS);
        while (k < edges.length && i32(u32(edges[k][0] - now)) <= 0) {
          edge(a, edges[k][1] === 1, edges[k][0]);
          k++;
        }
        update(a, now);
        var r = render(a, now);
        var dclass = a.frame === pf ? 0 : (a.frame === pf + 1 ? 1 : 2);
        if (a.cur.pattern !== pp || a.cur.level !== pl || r.blink !== pb ||
            r.level !== plev || dclass !== pd) {
          trace.push([tick, a.cur.pattern, a.cur.level, r.blink, a.frame, r.level]);
        }
        pp = a.cur.pattern; pl = a.cur.level; pb = r.blink; pf = a.frame;
        plev = r.level; pd = dclass;
      }
      return trace;
    }

    return { init: init, edge: edge, update: update, render: render,
             saveDue: saveDue, saved: saved, runScenario: runScenario,
             heldMs: heldMs };
  }

  return { make: make };
}());
