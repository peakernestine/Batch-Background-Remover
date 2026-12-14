const $ = (id) => document.getElementById(id),
  icon = (n) => '<img alt="" src="assets/' + n + '.svg">',
  num = (n) => n.toLocaleString("en-US");
const esc = (x) =>
  String(x ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const fmt = (n) => (n >= 1000 ? (n / 1000).toFixed(1) + "k" : n);
const size = (n) =>
  n > 1e9 ? (n / 1e9).toFixed(1) + " GB" : (n / 1e6).toFixed(1) + " MB";
const clock = (n) =>
  new Date(Math.min(86399, n) * 1000).toISOString().slice(11, 19);
const duration = (n) =>
  n >= 3600
    ? Math.floor(n / 3600) + "h " + Math.floor((n % 3600) / 60) + "m"
    : Math.floor(n / 60) + "m " + Math.floor(n % 60) + "s";
function html(id, v) {
  let el = $(id);
  if (el.last !== v) {
    el.innerHTML = v;
    el.last = v;
  }
}
let api,
  lastState = "",
  filter = "all",
  pinned = null,
  mode = "Split",
  lastPhoto = "",
  waiting = false,
  current,
  signature = "",
  generation = 0;
const defaults = {
  ratio: "1:1",
  width: 2000,
  pad: 10,
  bg: "Transparent",
  device: "Auto",
};
function cfg() {
  return Object.fromEntries(
    Object.keys(defaults).map((k) => [
      k,
      ["pad", "width"].includes(k) ? Number($(k).value) : $(k).value,
    ]),
  );
}
function settings(x) {
  for (let k in x) $(k).value = x[k];
  summary();
}
function summary() {
  let c = cfg(),
    [a, b] = c.ratio.split(":"),
    h = Math.round((c.width * b) / a);
  html(
    "summary",
    c.width +
      " × " +
      h +
      " PNG<small>" +
      esc(c.bg) +
      " · " +
      c.pad +
      "% padding · Proportions preserved</small>",
  );
  let i = document.querySelector(".summary i");
  i.style.setProperty("--w", 34 * Math.min(1, a / b) + "px");
  i.style.setProperty("--h", 34 * Math.min(1, b / a) + "px");
}
$("settings").oninput = summary;
$("defaults").onclick = () => settings(defaults);
summary();
function folders(s, ready) {
  for (let [id, path, kind, detail] of [
    ["input", s.src, "folder", num(s.count) + " images · " + size(s.size)],
    [
      "output",
      s.dst,
      "saved",
      s.done
        ? num(s.done) + " PNG files written"
        : s.dst
          ? "Save processed PNGs here"
          : "Required before starting",
    ],
  ]) {
    let el = $(id);
    el.className = path ? "" : "empty";
    el.disabled = !ready || s.busy;
    el.title = path || "Choose folder";
    html(
      id,
      !path && id === "input"
        ? "<i>" +
            icon("upload") +
            "</i>Drop images or a folder<small>or click to browse · JPG, PNG, WEBP, TIFF</small>"
        : "<i>" +
            icon(path ? kind : "empty") +
            '</i><div class="grow"><small>' +
            (id === "input" ? "Input" : "Output") +
            " folder</small><code>" +
            esc(path || "Choose where PNGs are saved") +
            "</code><small>" +
            detail +
            "</small></div>" +
            icon("more"),
    );
  }
}
function render(s) {
  current = s;
  let { state, count, done, failed, elapsed, rows } = s,
    ready = state === "Ready",
    paused = state === "Paused",
    end = state === "Completed",
    running = state === "Processing";
  if (lastState !== state) {
    document.body.className = state;
    if (ready) {
      if (lastState && s.error) settings(s.cfg);
      pinned = null;
      lastPhoto = "";
      signature = "";
      generation++;
      $("list").replaceChildren();
      $("preview").classList.remove("big");
      $("query").value = "";
      filter = "all";
    }
    if (!ready) settings(s.cfg);
    if (end && failed) {
      filter = "failed";
      $("query").value = "";
    }
    if (running) filter = "all";
    lastState = state;
  }
  folders(s, ready);
  $("settings").disabled = $("defaults").disabled = running || end;
  $("hint").textContent = ready
    ? "Defaults: 1:1 · 2000 px · 10% · Transparent · Auto"
    : paused
      ? "Paused. Setting changes apply only to remaining images."
      : end
        ? "Batch finished. Start a new batch to edit settings."
        : "Settings are locked while a batch is running. Pause to edit.";
  html(
    "runtime",
    icon("green") +
      (s.loaded
        ? s.device +
          (running
            ? " · BiRefNet loaded"
            : paused
              ? " idle · Model kept in memory"
              : " idle")
        : "Local processing · BiRefNet"),
  );
  $("title").textContent = s.name;
  html(
    "badge",
    icon(ready ? "gray" : paused ? "amber" : end ? "green" : "purple") + state,
  );
  $("subtitle").textContent =
    s.message ||
    (ready
      ? !count
        ? "Add an input and output folder to begin"
        : !s.dst
          ? "Choose an output folder to begin"
          : "Ready to process " + num(count) + " images"
      : paused
        ? "Progress saved · Resume continues with remaining images"
        : end
          ? duration(elapsed) +
            " total · " +
            num(failed) +
            " images need attention"
          : "Progress saved automatically · BiRefNet on " + s.device);
  $("error").hidden = !s.error;
  $("error").firstElementChild.textContent = s.error;
  $("restore").hidden = !ready || !s.restore;
  if (s.restore) {
    let r = s.restore;
    $("restore").children[1].innerHTML =
      "Unfinished batch found: " +
      esc(r.name) +
      "<small>" +
      num(r.processed) +
      " of " +
      num(r.count) +
      " images processed · " +
      new Date(r.when * 1000).toLocaleString() +
      " · Settings saved with the batch</small>";
  }
  let btn = $("action");
  btn.dataset.act = ready
    ? "start"
    : running
      ? "pause"
      : paused
        ? "resume"
        : "new";
  btn.className = running ? "" : "primary";
  btn.disabled = ready
    ? !s.src || !s.dst || s.busy
    : running
      ? s.message.startsWith("Pausing")
      : s.busy;
  html(
    "action",
    ready
      ? icon("play") + "Start / Resume"
      : running
        ? icon("pause") + "Pause"
        : paused
          ? icon("play") + "Resume"
          : icon("next") + "New batch",
  );
  $("back").hidden = !paused;
  if (ready) {
    $("headline").textContent = count
      ? num(count) + " images selected"
      : "Drop a folder of product images";
    if (count)
      html(
        "description",
        esc(s.src) +
          " · " +
          size(s.size) +
          "<br>" +
          (s.dst
            ? "Start when you’re ready."
            : "Choose an output folder in the sidebar."),
      );
    else
      html(
        "description",
        "Batch Studio scans sub-folders, skips images already in the output folder,<br>and keeps going if a file fails.",
      );
    return;
  }
  $("open").className = end ? "" : "ghost";
  html("open", icon(end ? "choose" : "open") + "Open output");
  $("retry").disabled = !failed || s.busy;
  html("retry", icon("retry") + "Retry failed (" + num(failed) + ")");
  let n = done + failed,
    pending = count - n,
    avg = n ? elapsed / n : 0,
    eta = avg * pending,
    pct = (((end ? done : n) * 100) / (count || 1)).toFixed(1) + "%";
  $("pct").textContent = pct;
  $("counts").textContent =
    num(end ? done : n) +
    " of " +
    num(count) +
    (end ? " images saved · " + num(failed) + " failed" : " images processed");
  $("eta").textContent = end
    ? "Done"
    : paused
      ? "Paused"
      : eta
        ? "ETA  " + clock(eta)
        : "Estimating…";
  let track = document.querySelector(".track");
  track.children[0].style.width = (100 * done) / count + "%";
  track.children[1].style.width = (100 * failed) / count + "%";
  html(
    "metrics",
    icon("gauge") +
      "Speed <code>" +
      (avg ? (1 / avg).toFixed(1) : "—") +
      " img/s</code>" +
      icon("time") +
      "Elapsed <code>" +
      clock(elapsed) +
      "</code>" +
      icon("time") +
      "Avg / image <code>" +
      avg.toFixed(2) +
      " s</code>" +
      icon(end ? "completeDot" : paused ? "pauseDot" : "doneDot") +
      "<span>Completed</span>" +
      icon("failDot") +
      "<span>Failed</span>" +
      icon("pendingDot") +
      "<span>Pending</span>",
  );
  html(
    "stats",
    [
      [
        "check",
        "Completed",
        num(done),
        ((100 * done) / count).toFixed(1) + "% of " + num(count),
      ],
      ["layers", "Pending", num(pending), pending ? "In queue" : "Queue empty"],
      [
        "alert",
        "Failed",
        num(failed),
        end ? "Retry or export the list" : "Ready to retry",
      ],
      [
        "clock",
        end ? "Total time" : "Remaining",
        paused ? "Paused" : end ? duration(elapsed) : eta ? duration(eta) : "—",
        end
          ? "Avg " + avg.toFixed(2) + " s per image"
          : paused
            ? "≈ " + duration(eta) + " left when resumed"
            : eta
              ? "Finishes ≈ " +
                new Date(Date.now() + eta * 1000).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })
              : "Estimating…",
      ],
    ]
      .map(
        ([i, l, v, d]) =>
          '<article class="box"><div class="line"><i>' +
          icon(i) +
          "</i>" +
          l +
          "</div><strong>" +
          v +
          "</strong><small>" +
          d +
          "</small></article>",
      )
      .join(""),
  );
  html(
    "filters",
    [
      ["All", count],
      ["Done", done],
      ["Pending", pending],
      ["Failed", failed],
    ]
      .map(
        ([l, v]) =>
          '<button data-filter="' +
          l.toLowerCase() +
          '" class="' +
          (filter === l.toLowerCase() ? "selected" : "") +
          '">' +
          l +
          "<code>" +
          fmt(v) +
          "</code></button>",
      )
      .join(""),
  );
  $("log").textContent =
    end && failed
      ? num(failed) + " failed · list saved to failed-images.csv"
      : "Live feed · up to 200 events · log in output/_batch_log.csv";
  let sig = JSON.stringify([rows, pinned?.i, state]);
  if (sig !== signature) {
    signature = sig;
    let list = $("list"),
      prev = new Map([...list.children].map((e) => [e.dataset.key, e])),
      parts = [];
    for (let r of rows) {
      let key = r.i + ":" + r.status + ":" + r.info,
        el = prev.get(key);
      if (!el) {
        el = document.createElement("button");
        el.dataset.key = key;
        el.title = r.name + " " + r.info;
        let status = r.status;
        el.innerHTML =
          '<i class="thumb"></i><div class="grow"><div>' +
          esc(r.name) +
          "</div><small>" +
          esc(
            status === "failed"
              ? r.info
              : size(r.size) +
                  " · " +
                  (r.info ||
                    (status === "processing"
                      ? "removing background…"
                      : "queued")),
          ) +
          '</small></div><span class="tag">' +
          icon(
            {
              done: "green",
              failed: "red",
              processing: "purple",
              pending: "gray",
            }[status],
          ) +
          status[0].toUpperCase() +
          status.slice(1) +
          "</span>";
        el.onclick = () => {
          pinned = pinned?.i === r.i ? null : r;
          lastPhoto = "";
          render(current);
        };
        el.dataset.index = r.i;
      }
      el.className = "row " + r.status + (pinned?.i === r.i ? " picked" : "");
      parts.push(el);
    }
    observer.disconnect();
    list.replaceChildren(...parts);
    if (!parts.length) list.textContent = "No matching images";
    parts.forEach((el) => {
      if (!el.dataset.seen) observer.observe(el);
    });
  }
  let item = pinned
    ? rows.find((r) => r.i === pinned.i) || pinned
    : s.preview || rows[0];
  let key = item
    ? [item.i, item.status, item.info, done === 0].join(":")
    : "empty";
  if (key !== lastPhoto) {
    lastPhoto = key;
    showPhoto(item);
  }
  if (!item)
    $("placeholder").textContent = s.message || "Waiting for the first image…";
}
const observer = new IntersectionObserver((entries) =>
  entries.forEach(async (x) => {
    if (!x.isIntersecting) return;
    let el = x.target;
    el.dataset.seen = 1;
    observer.unobserve(el);
    let pic = await api.photo(+el.dataset.index, "thumb");
    if (pic) el.firstChild.style.backgroundImage = "url(" + pic.url + ")";
  }),
);
async function showPhoto(item) {
  let seq = ++generation;
  $("filename").textContent = item?.name || "Image preview";
  $("dims").textContent = "";
  $("placeholder").hidden = false;
  $("placeholder").textContent = "Loading preview…";
  if (!item) return;
  let [a, b] = await Promise.all(
    [mode === "Split" ? "aligned" : "original", "result"].map((k) =>
      api.photo(item.i, k),
    ),
  );
  if (seq !== generation) return;
  if (!a) {
    $("placeholder").textContent = item.info || "Preview unavailable";
    return;
  }
  $("before").src = a.url;
  $("after").src = b?.url || a.url;
  $("canvas").dataset.only = b ? "" : "yes";
  $("dims").textContent =
    a.dims + (b ? "  →  " + b.dims + " PNG" : " · Original");
  $("resultLabel").textContent = "Result · " + current.cfg.bg;
  $("placeholder").hidden = true;
  display();
}
function display() {
  $("canvas").className = $("canvas").dataset.only
    ? "original"
    : mode === "Split"
      ? ""
      : mode === "Result"
        ? "result"
        : "side";
  document
    .querySelectorAll("#modes button")
    .forEach((el) => el.classList.toggle("selected", el.textContent === mode));
  let z = $("zoom").value;
  for (let i of [$("before"), $("after")]) {
    i.style.objectFit = z === "Fill" ? "cover" : "contain";
    i.style.transform = "scale(" + (z === "200%" ? 2 : 1) + ")";
    i.style.transformOrigin = z === "200%" ? "top left" : "center";
    i.style.objectFit = z === "100%" ? "none" : i.style.objectFit;
  }
}
$("split").oninput = (e) =>
  $("canvas").style.setProperty("--pos", e.target.value + "%");
$("zoom").onchange = display;
$("expand").onclick = () => $("preview").classList.toggle("big");
$("search").onclick = () => {
  let q = $("query");
  q.hidden = !q.hidden;
  q.value = "";
  q.focus();
  poll();
};
$("query").oninput = () => poll();
document.onkeydown = (e) => {
  if (e.key === "Escape") {
    $("preview").classList.remove("big");
    pinned = null;
    lastPhoto = "";
  }
};
document.onclick = async (e) => {
  let b = e.target.closest("button");
  if (!b || !api) return;
  let { pick, act, filter: f } = b.dataset;
  if (pick) await api.choose(pick);
  if (act) {
    if (act === "start" || act === "resume" || act === "retry") {
      if (!$("width").reportValidity() || !$("pad").reportValidity()) return;
    }
    if (act === "new") settings(defaults);
    await api.command(act === "resume" ? "start" : act, cfg());
  }
  if (f) {
    filter = f;
    $("list").scrollTop = 0;
  }
  if (b.parentElement.id === "modes") {
    mode = b.textContent;
    lastPhoto = "";
    display();
  }
  poll();
};
for (let type of ["dragover", "dragenter", "dragleave", "drop"])
  document.addEventListener(type, (e) => {
    e.preventDefault();
    document.body.classList.toggle(
      "drag",
      ["dragover", "dragenter"].includes(type),
    );
  });
async function poll() {
  if (!api || waiting) return;
  waiting = true;
  try {
    render(await api.snapshot(filter, $("query").value));
  } catch (e) {
    $("error").hidden = false;
    $("error").firstElementChild.textContent = e.message;
  } finally {
    waiting = false;
  }
}
function connect() {
  if (api) return;
  api = window.pywebview.api;
  poll();
  setInterval(poll, 450);
}
window.addEventListener("pywebviewready", connect);
if (window.pywebview?.api) connect();
