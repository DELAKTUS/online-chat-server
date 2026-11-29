import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const MAX_SHIFT_PX = 3;
const SAMPLER = "window.__errs = [];\naddEventListener(\"error\", (e) => window.__errs.push(String(e.message)), true);\nwindow.__pages = [];\nwindow.__cur = null;\nwindow.__pending = 0;\nconst scroller = () => document.querySelector(\"[data-virtuoso-scroller]\");\nconst refTop = (rec) => {\n  const el = rec.refSeq != null && document.querySelector('[data-seq=\"' + rec.refSeq + '\"]');\n  return el ? Math.round(el.getBoundingClientRect().top) : null;\n};\nlet probe = null;\nlet flip = false;\nconst frame = () => {\n  const rec = window.__cur;\n  if (rec && scroller()) {\n    const t = Math.round(performance.now());\n    if (!probe) {\n      probe = document.createElement(\"div\");\n      probe.style.cssText = \"position:fixed;top:0;left:0;height:1px;width:1px;opacity:0;pointer-events:none\";\n      document.body.appendChild(probe);\n    }\n    flip = !flip;\n    probe.style.width = flip ? \"2px\" : \"1px\";\n    const ro = new ResizeObserver(() => {\n      ro.disconnect();\n      if (window.__cur === rec) rec.late.push([t, refTop(rec)]);\n    });\n    ro.observe(probe);\n  }\n  requestAnimationFrame(frame);\n};\nrequestAnimationFrame(frame);\nconst originalFetch = window.fetch.bind(window);\nwindow.fetch = (input, init) => {\n  const url = input instanceof Request ? input.url : String(input);\n  if (!(url.includes(\"before_seq\") && url.includes(\"limit=50\"))) return originalFetch(input, init);\n  const box = scroller().getBoundingClientRect();\n  const rows = [...document.querySelectorAll(\"[data-seq]\")]\n    .map((el) => ({ seq: Number(el.dataset.seq), r: el.getBoundingClientRect() }))\n    .filter(({ r }) => r.top >= box.top && r.bottom <= box.bottom);\n  const ref = rows[Math.floor(rows.length / 2)];\n  const rec = { url: url.split(\"?\")[1], refSeq: ref ? ref.seq : null, refY0: ref ? Math.round(ref.r.top) : null, tResp: null, late: [] };\n  window.__cur = rec;\n  window.__pending++;\n  const reply = originalFetch(input, init);\n  reply.then(\n    () => {\n      rec.tResp = Math.round(performance.now());\n      setTimeout(() => {\n        window.__pages.push(rec);\n        window.__cur = null;\n        window.__pending--;\n      }, 900);\n    },\n    () => {\n      window.__pending--;\n    },\n  );\n  return reply;\n};";

const [chatUrl, email, password, scenario, pagesArg] = process.argv.slice(2);
const wanted = Number(pagesArg);
if (!chatUrl || !email || !password || !["idle-js", "wheel-burst"].includes(scenario) || !Number.isInteger(wanted) || wanted < 1) {
  console.log("usage: history_prepend_frames.mjs <chat-url> <email> <password> <idle-js|wheel-burst> <pages>");
  process.exit(2);
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

class CouldNotMeasure extends Error {}

async function measure(send, listeners, evaluate) {
  const origin = new URL(chatUrl).origin;
  const loaded = () =>
    new Promise((resolve) => {
      const listener = (m) => {
        if (m.method !== "Page.loadEventFired") return;
        listeners.splice(listeners.indexOf(listener), 1);
        resolve();
      };
      listeners.push(listener);
    });

  await send("Emulation.setDeviceMetricsOverride", { width: 1200, height: 800, deviceScaleFactor: 1, mobile: false });
  if (process.env.THROTTLE) await send("Emulation.setCPUThrottlingRate", { rate: Number(process.env.THROTTLE) });
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Page.addScriptToEvaluateOnNewDocument", { source: SAMPLER });

  let ready = loaded();
  await send("Page.navigate", { url: origin + "/login" });
  await ready;
  const status = await evaluate(
    `fetch("/api/v1/auth/login", { method: "POST", headers: { "content-type": "application/json" }, body: ${JSON.stringify(
      JSON.stringify({ email, password, keep_signed_in: true }),
    )} }).then((r) => r.status)`,
  );
  if (status !== 200) throw new CouldNotMeasure(`login ${status}`);

  ready = loaded();
  await send("Page.navigate", { url: chatUrl });
  await ready;
  const opened = Date.now();
  while (!(await evaluate('document.querySelector("[data-seq]") !== null'))) {
    if (Date.now() - opened > 20000) throw new CouldNotMeasure("no message row within 20 s");
    await sleep(100);
  }
  await sleep(1200);

  const centre = await evaluate(
    `(() => { const r = document.querySelector("[data-virtuoso-scroller]").getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`,
  );
  const started = Date.now();
  while (Date.now() - started < wanted * 3000 + 30000) {
    if ((await evaluate("window.__pages.length")) >= wanted) break;
    if ((await evaluate("window.__pending")) > 0) {
      await sleep(30);
      continue;
    }
    if (scenario === "idle-js") {
      await evaluate('document.querySelector("[data-virtuoso-scroller]").scrollTop = 0');
      await sleep(60);
    } else if (scenario === "wheel-burst") {
      await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: centre.x, y: centre.y });
      await send("Input.dispatchMouseEvent", { type: "mouseWheel", x: centre.x, y: centre.y, deltaX: 0, deltaY: -1500 });
      await sleep(120);
    }
  }
  await sleep(300);
  return { pages: await evaluate("window.__pages"), windowErrors: await evaluate("window.__errs") };
}

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "history-prepend-frames-"));
  const chrome = spawn(
    CHROME,
    ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check", "about:blank"],
    { stdio: ["ignore", "ignore", "pipe"] },
  );
  try {
    const endpoint = await new Promise((resolve, reject) => {
      let log = "";
      const timer = setTimeout(() => reject(new CouldNotMeasure("Chrome did not start")), 15000);
      chrome.on("error", (e) => reject(new CouldNotMeasure(`Chrome did not start: ${e.message}`)));
      chrome.on("exit", () => reject(new CouldNotMeasure("Chrome exited at start")));
      chrome.stderr.on("data", (chunk) => {
        log += chunk;
        const match = log.match(/DevTools listening on (ws:\/\/\S+)/);
        if (match) {
          clearTimeout(timer);
          resolve(match[1]);
        }
      });
    });

    const ws = new WebSocket(endpoint);
    await new Promise((resolve, reject) => {
      ws.onopen = resolve;
      ws.onerror = () => reject(new CouldNotMeasure("DevTools connection failed"));
    });
    let nextId = 0;
    const replies = new Map();
    const listeners = [];
    const consoleErrors = [];
    const exceptions = [];
    ws.onmessage = ({ data }) => {
      const m = JSON.parse(data);
      if (m.id) {
        const reply = replies.get(m.id);
        replies.delete(m.id);
        if (m.error) reply.reject(new Error(m.error.message));
        else reply.resolve(m.result);
        return;
      }
      if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
        consoleErrors.push(m.params.args.map((a) => a.value ?? a.description).join(" "));
      } else if (m.method === "Runtime.exceptionThrown") {
        const details = m.params.exceptionDetails;
        exceptions.push(details.exception?.description ?? details.text);
      }
      for (const listener of [...listeners]) listener(m);
    };
    const send = (method, params = {}, sessionId) =>
      new Promise((resolve, reject) => {
        const id = ++nextId;
        replies.set(id, { resolve, reject });
        ws.send(JSON.stringify({ id, method, params, sessionId }));
      });

    const { targetId } = await send("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
    const pageSend = (method, params) => send(method, params, sessionId);
    const evaluate = async (expression) => {
      const { result, exceptionDetails } = await pageSend("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
      return result.value;
    };

    const { pages, windowErrors } = await measure(pageSend, listeners, evaluate);

    const measured = pages.filter((p) => p.refY0 !== null);
    const results = measured.map((p) => {
      const dys = p.late.filter(([t]) => t >= p.tResp).map(([, y]) => (y === null ? Infinity : Math.abs(y - p.refY0)));
      return { url: p.url, max: Math.max(0, ...dys), last: dys.length ? dys[dys.length - 1] : 0 };
    });
    const shifted = results.filter((r) => r.max > MAX_SHIFT_PX);
    const lasting = results.filter((r) => r.last > MAX_SHIFT_PX);

    console.log(
      `pages ${pages.length} measured ${measured.length} shifted ${shifted.length} lasting ${lasting.length} window_errors ${windowErrors.length} console_errors ${consoleErrors.length} exceptions ${exceptions.length}`,
    );
    for (const [label, list] of [["window_error", windowErrors], ["console_error", consoleErrors], ["exception", exceptions]]) {
      for (const [text, count] of Map.groupBy(list, (x) => x).entries()) console.log(`${label} x${count.length}: ${text}`);
    }
    for (const r of shifted) console.log(`shifted ${r.url} max_dy ${r.max === Infinity ? "gone" : r.max} last_dy ${r.last === Infinity ? "gone" : r.last}`);

    if (exceptions.length || consoleErrors.length || windowErrors.some((m) => !m.startsWith("ResizeObserver loop"))) return "page reported errors";
    if (measured.length < wanted) return `measured ${measured.length} of ${wanted} pages before the time cap`;
    if (shifted.length || lasting.length) return `${shifted.length} shifted and ${lasting.length} lasting pages`;
    return null;
  } finally {
    if (chrome.exitCode === null) {
      const exited = new Promise((resolve) => chrome.once("exit", resolve));
      chrome.kill();
      await exited;
    }
    fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
  }
}

let failure;
try {
  failure = await main();
} catch (e) {
  failure = e.message;
}
if (failure) {
  console.log(`FAIL history-prepend-frames: ${failure}`);
  process.exitCode = 1;
} else {
  console.log("ok   history-prepend-frames");
}
