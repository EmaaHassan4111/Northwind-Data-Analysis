# ==============================================================================
# app.py  -  Flask version (landing page + dashboard view)
# ------------------------------------------------------------------------------
# How it works:
#   1. Open http://localhost:5000 -> a landing page with a button.
#   2. Click the button -> the browser calls the Flask route /run-report.
#   3. That route RUNS test2_cursor.py, which queries PostgreSQL right now and
#      builds a brand-new northwind_report.html.
#   4. Flask sends back the new report (plus the script's console output) and
#      the page switches to a dashboard view that displays it.
#
# Put this file in the SAME folder as test2_cursor.py.
# ==============================================================================

import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, jsonify

BASE_DIR = Path(__file__).resolve().parent

# --- settings you may change -------------------------------------------------
SCRIPT_NAME = "test2_cursor.py"          # the Python file that builds the report
REPORT_NAME = "northwind_report.html"    # the HTML file that script writes
TIMEOUT_SECONDS = 180
# -----------------------------------------------------------------------------

app = Flask(__name__)
run_lock = threading.Lock()  # stops two runs from overlapping

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Northwind Analytics Hub</title>
<style>
  :root {
    --navy: #1b365d; --teal: #0f766e; --orange: #e15f41;
    --ink: #1f2937; --muted: #6b7280; --bg: #f1f5f9; --card: #ffffff; --line: #e2e8f0;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: 'Segoe UI', Roboto, Arial, sans-serif; background: var(--bg); color: var(--ink); }
  [hidden] { display: none !important; }

  /* ---------- top navigation ---------- */
  .topbar { background: var(--navy); color: #fff; display: flex; align-items: center;
            justify-content: space-between; padding: 14px 40px; }
  .brand { display: flex; align-items: center; gap: 12px; font-weight: 700; font-size: 18px; }
  .logo { width: 34px; height: 34px; border-radius: 9px; background: var(--orange);
          display: grid; place-items: center; font-weight: 800; }
  .topbar small { opacity: .75; font-size: 13px; }

  main { max-width: 1150px; margin: 0 auto; padding: 0 20px 50px; }

  /* ---------- hero ---------- */
  .hero { margin: 28px 0; padding: 54px 44px; border-radius: 18px; color: #fff;
          background: linear-gradient(135deg, #1b365d 0%, #0f766e 100%); position: relative; overflow: hidden; }
  .hero::after { content: ""; position: absolute; right: -80px; top: -80px; width: 320px; height: 320px;
                 border-radius: 50%; background: rgba(255,255,255,.08); }
  .hero h1 { margin: 0 0 12px; font-size: 38px; line-height: 1.15; max-width: 640px; }
  .hero p { margin: 0 0 26px; font-size: 17px; max-width: 620px; opacity: .92; line-height: 1.55; }
  .btn { background: var(--orange); color: #fff; border: 0; border-radius: 10px; padding: 14px 28px;
         font-size: 16px; font-weight: 700; cursor: pointer; transition: transform .1s, filter .15s; }
  .btn:hover { filter: brightness(1.08); transform: translateY(-1px); }
  .btn:disabled { background: #9ca3af; cursor: wait; transform: none; }
  .btn.ghost { background: transparent; color: var(--navy); border: 1px solid var(--line); padding: 9px 16px;
               font-size: 14px; font-weight: 600; }
  .btn.ghost:hover { background: #f8fafc; }
  .hint { margin-left: 14px; font-size: 14px; opacity: .9; }

  /* ---------- stat strip ---------- */
  .strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 30px; }
  .strip div { background: var(--card); border-radius: 12px; padding: 16px 18px; border: 1px solid var(--line); }
  .strip b { display: block; font-size: 20px; color: var(--navy); }
  .strip span { font-size: 13px; color: var(--muted); }

  h2.section { font-size: 20px; margin: 34px 0 16px; color: var(--navy); }

  /* ---------- feature cards ---------- */
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
  .feature { background: var(--card); border-radius: 14px; padding: 22px; border: 1px solid var(--line); }
  .icon { width: 42px; height: 42px; border-radius: 11px; display: grid; place-items: center;
          color: #fff; font-weight: 800; margin-bottom: 14px; }
  .feature h3 { margin: 0 0 6px; font-size: 16px; }
  .feature p { margin: 0; font-size: 14px; color: var(--muted); line-height: 1.5; }

  /* ---------- how it works ---------- */
  .steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; counter-reset: s; }
  .step { background: var(--card); border-radius: 14px; padding: 22px 22px 22px 70px; border: 1px solid var(--line);
          position: relative; counter-increment: s; }
  .step::before { content: counter(s); position: absolute; left: 20px; top: 20px; width: 34px; height: 34px;
                  border-radius: 50%; background: var(--teal); color: #fff; display: grid; place-items: center; font-weight: 700; }
  .step h3 { margin: 0 0 4px; font-size: 16px; }
  .step p { margin: 0; font-size: 14px; color: var(--muted); line-height: 1.5; }

  /* ---------- error banner ---------- */
  #error { background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; border-radius: 12px; padding: 16px;
           margin: 24px 0 0; white-space: pre-wrap; font-family: Consolas, monospace; font-size: 13px; }

  /* ---------- dashboard view ---------- */
  .toolbar { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px 20px;
             margin: 28px 0 16px; display: flex; flex-wrap: wrap; gap: 14px; align-items: center; justify-content: space-between; }
  .toolbar h1 { margin: 0; font-size: 22px; color: var(--navy); }
  .meta { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
  .chip { background: #ecfdf5; color: var(--teal); border-radius: 999px; padding: 4px 12px; font-size: 12px; font-weight: 600; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .actions select { padding: 9px 10px; border-radius: 8px; border: 1px solid var(--line); font-size: 14px; background: #fff; }
  .actions .btn { padding: 10px 18px; font-size: 14px; }
  .frame-wrap { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 10px; }
  iframe { width: 100%; min-height: 600px; border: 0; border-radius: 10px; background: #fff; display: block; }
  details { margin-top: 16px; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 12px 16px; }
  summary { cursor: pointer; font-weight: 600; color: var(--navy); }
  pre { background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 10px; overflow: auto; font-size: 12.5px;
        max-height: 320px; margin: 12px 0 0; }
  footer { text-align: center; color: var(--muted); font-size: 13px; padding: 10px 0 30px; }
</style>
</head>
<body>

<div class="topbar">
  <div class="brand"><div class="logo">N</div> Northwind Analytics Hub</div>
  <small>PostgreSQL &middot; Python &middot; Flask</small>
</div>

<main>
  <div id="error" hidden></div>

  <!-- ================= LANDING VIEW ================= -->
  <section id="landing">
    <div class="hero">
      <h1>Sales insights, generated live from your database.</h1>
      <p>Nothing here is pre-built. Every time you click the button, the Python script runs,
         queries PostgreSQL, and rebuilds the executive dashboard from the latest data.</p>
      <button class="btn" id="runBtn">Run &amp; Show Dashboard</button>
      <span class="hint" id="hint">Takes a few seconds</span>
    </div>

    <div class="strip">
      <div><b>6 tables</b><span>joined into one analytical dataset</span></div>
      <div><b>4 KPIs</b><span>revenue, orders, average order, units</span></div>
      <div><b>3 breakdowns</b><span>category, country, employee</span></div>
      <div><b>0 stale data</b><span>the report is rebuilt on every run</span></div>
    </div>

    <h2 class="section">What you will see in the dashboard</h2>
    <div class="grid">
      <div class="feature"><div class="icon" style="background:#1b365d">$</div>
        <h3>Executive KPIs</h3><p>Total net revenue, number of orders, average order value and units sold at a glance.</p></div>
      <div class="feature"><div class="icon" style="background:#0f766e">&#9646;&#9646;</div>
        <h3>Revenue by category</h3><p>A chart and a table showing which product categories bring in the most money.</p></div>
      <div class="feature"><div class="icon" style="background:#e15f41">&#9678;</div>
        <h3>Top 5 countries</h3><p>The markets with the highest net sales and how many orders each produced.</p></div>
      <div class="feature"><div class="icon" style="background:#7c3aed">&#9733;</div>
        <h3>Top 3 employees</h3><p>The best performing sales people ranked by the revenue they generated.</p></div>
    </div>

    <h2 class="section">How it works</h2>
    <div class="steps">
      <div class="step"><h3>You click the button</h3><p>The page sends a request to the Flask server running on your computer.</p></div>
      <div class="step"><h3>Python runs the analysis</h3><p>Flask launches the script, which pulls fresh rows from PostgreSQL and calculates every metric.</p></div>
      <div class="step"><h3>The dashboard appears</h3><p>The newly generated report is returned and displayed right here, with the latest numbers.</p></div>
    </div>
  </section>

  <!-- ================= DASHBOARD VIEW ================= -->
  <section id="dashboard" hidden>
    <div class="toolbar">
      <div>
        <h1>Northwind Sales Dashboard</h1>
        <div class="meta">
          <span class="chip">Updated: <span id="updated">-</span></span>
          <span class="chip">Build time: <span id="duration">-</span></span>
          <span class="chip">Runs this session: <span id="count">0</span></span>
        </div>
      </div>
      <div class="actions">
        <button class="btn ghost" id="homeBtn">&larr; Overview</button>
        <select id="auto" title="Auto refresh">
          <option value="0">Auto-refresh: off</option>
          <option value="30">Every 30 seconds</option>
          <option value="60">Every 60 seconds</option>
        </select>
        <button class="btn ghost" id="downloadBtn">Download</button>
        <button class="btn ghost" id="fullBtn">Full screen</button>
        <button class="btn" id="refreshBtn">Refresh data</button>
      </div>
    </div>

    <div class="frame-wrap"><iframe id="frame" title="Northwind report"></iframe></div>

    <details>
      <summary>Execution log (what the Python file printed)</summary>
      <pre id="log"></pre>
    </details>
  </section>
</main>

<footer>Data source: PostgreSQL database &middot; Report rebuilt by Python on every run</footer>

<script>
  const $ = (id) => document.getElementById(id);
  let running = false, timer = null, lastHtml = "", runs = 0;

  function setBusy(busy) {
    $("runBtn").disabled = busy;
    $("refreshBtn").disabled = busy;
    $("runBtn").textContent = busy ? "Running..." : "Run & Show Dashboard";
    $("refreshBtn").textContent = busy ? "Running..." : "Refresh data";
    $("hint").textContent = busy ? "Querying the database, please wait" : "Takes a few seconds";
  }

  function showView(name) {
    $("landing").hidden = name !== "landing";
    $("dashboard").hidden = name !== "dashboard";
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function runReport() {
    if (running) return;
    running = true;
    setBusy(true);
    $("error").hidden = true;
    try {
      const res = await fetch("/run-report?t=" + Date.now(), { cache: "no-store" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unknown error");

      lastHtml = data.html;
      $("frame").srcdoc = data.html;
      $("updated").textContent = data.generated_at;
      $("duration").textContent = data.seconds + " s";
      $("count").textContent = ++runs;
      $("log").textContent = data.log || "(the script printed nothing)";
      showView("dashboard");
    } catch (err) {
      $("error").textContent = "The report could not be generated.\n\n" + err.message;
      $("error").hidden = false;
    } finally {
      running = false;
      setBusy(false);
    }
  }

  // make the iframe as tall as the report so there is only one scrollbar
  $("frame").addEventListener("load", () => {
    try {
      const doc = $("frame").contentDocument;
      $("frame").style.height = (doc.documentElement.scrollHeight + 20) + "px";
    } catch (e) { /* ignore */ }
  });

  $("runBtn").addEventListener("click", runReport);
  $("refreshBtn").addEventListener("click", runReport);

  $("homeBtn").addEventListener("click", () => {
    $("auto").value = "0";
    clearInterval(timer);
    showView("landing");
  });

  $("auto").addEventListener("change", (e) => {
    clearInterval(timer);
    const seconds = parseInt(e.target.value, 10);
    if (seconds > 0) timer = setInterval(runReport, seconds * 1000);
  });

  $("downloadBtn").addEventListener("click", () => {
    if (!lastHtml) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lastHtml], { type: "text/html" }));
    a.download = "northwind_report.html";
    a.click();
  });

  $("fullBtn").addEventListener("click", () => {
    if ($("frame").requestFullscreen) $("frame").requestFullscreen();
  });
</script>
</body>
</html>
"""


@app.route("/")
def home():
    """Landing page (the dashboard view is inside it, hidden until the first run)."""
    return Response(PAGE, mimetype="text/html")


@app.route("/run-report")
def run_report():
    """Run the Python script, then return the freshly generated report as JSON."""
    report_path = BASE_DIR / REPORT_NAME

    with run_lock:
        # Delete the old report first so an old file can never be shown by mistake.
        if report_path.exists():
            report_path.unlink()

        started = time.perf_counter()
        try:
            result = subprocess.run(
                [sys.executable, SCRIPT_NAME],
                cwd=BASE_DIR,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                timeout=TIMEOUT_SECONDS,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
        except subprocess.TimeoutExpired:
            return jsonify(error=f"The script took longer than {TIMEOUT_SECONDS} seconds."), 500
        seconds = round(time.perf_counter() - started, 1)

        if result.returncode != 0 or not report_path.exists():
            details = (result.stderr or result.stdout or "No output from the script.")[-3000:]
            return jsonify(error=f"{SCRIPT_NAME} failed:\n\n{details}"), 500

        html = report_path.read_text(encoding="utf-8")

    response = jsonify(
        html=html,
        log=result.stdout[-6000:],
        seconds=seconds,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    response.headers["Cache-Control"] = "no-store"
    return response


if __name__ == "__main__":
    if not (BASE_DIR / SCRIPT_NAME).exists():
        sys.exit(f"Cannot find {SCRIPT_NAME} in {BASE_DIR}. Put both files in the same folder.")
    app.run(host="127.0.0.1", port=5000, debug=False)
