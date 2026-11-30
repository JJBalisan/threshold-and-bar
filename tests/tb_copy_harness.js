/**
 * @fileoverview Clicks index.html's Copy button under a fake clock.
 *
 * Usage: node tb_copy_harness.js <script.js> <clicks.json>
 *
 * clicks.json is a list of times in ms. The harness runs the page
 * script, clicks Copy at each time (letting the clipboard promise
 * settle), runs every timer still pending, and prints one JSON object:
 *   label: the button's text at the end
 *   errors: uncaught errors
 */

'use strict';

const fs = require('fs');
const vm = require('vm');

/** A stub element with only what the copy handler needs. */
class El {
  /** @param {string} text Initial text. */
  constructor(text) {
    this.textContent = text;
    this.value = '';
    this.listeners = {};
  }

  addEventListener(type, fn) {
    (this.listeners[type] = this.listeners[type] || []).push(fn);
  }

  select() {}
}

/** Runs the clicks and prints the result. */
async function main() {
  const src = fs.readFileSync(process.argv[2], 'utf8');
  const clicks = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  const errors = [];
  const byId = {feedurl: new El(''), copy: new El('Copy'), eplist: new El('')};

  let now = 0;
  let nextId = 1;
  const timers = new Map();
  const fakeSetTimeout = (fn, ms) => {
    const id = nextId++;
    timers.set(id, {at: now + (ms || 0), fn});
    return id;
  };
  const fakeClearTimeout = (id) => { timers.delete(id); };
  const runUntil = (t) => {
    for (;;) {
      let due = null;
      timers.forEach((v, k) => {
        if (v.at <= t && (due === null || v.at < timers.get(due).at)) {
          due = k;
        }
      });
      if (due === null) break;
      const {at, fn} = timers.get(due);
      timers.delete(due);
      now = at;
      fn();
    }
    now = t;
  };
  const settle = async () => {
    for (let i = 0; i < 5; i++) {
      await new Promise((r) => setImmediate(r));
    }
  };

  const sandbox = {
    document: {
      getElementById: (id) => byId[id] || null,
      createElement: () => new El(''),
    },
    location: {href: 'https://example.invalid/tb/index.html'},
    navigator: {clipboard: {writeText: () => Promise.resolve()}},
    // The episode list is not under test: its fetch never settles.
    fetch: () => new Promise(() => {}),
    URL,
    console,
    setTimeout: fakeSetTimeout,
    clearTimeout: fakeClearTimeout,
    Promise,
    Array,
    String,
    Error,
    TypeError,
  };

  try {
    vm.runInNewContext(src, sandbox, {filename: 'index.html<script>'});
    for (const t of clicks) {
      runUntil(t);
      const btn = byId.copy;
      (btn.listeners.click || []).forEach((fn) => fn.call(btn, {}));
      await settle();
    }
    runUntil(Infinity);
  } catch (e) {
    errors.push('uncaught: ' + String(e));
  }
  process.stdout.write(JSON.stringify({label: byId.copy.textContent, errors}));
}

main();
