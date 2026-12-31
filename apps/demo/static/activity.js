const POLL_MS = 400;
const SAMPLE = "sony";
const OPEN = "activity-open";
const phone = document.querySelector("iframe");

const STYLE = `
  :host { font: 15px/1.45 system-ui; color: #17171c; }
  details { width: 320px; box-sizing: border-box; padding: 16px; border-radius: 16px; background: #fff; }
  :host(.floating) { position: fixed; z-index: 50; right: 16px; bottom: 16px; }
  :host(.floating) details { max-width: calc(100vw - 32px); border: 1px solid #8a8a93; }
  :host(.floating) details:not([open]) { width: auto; padding: 8px 16px; }
  @media (max-width: 47.99rem) { :host(.floating) { bottom: 220px; } }
  summary { font-weight: 600; cursor: pointer; }
  button { width: 100%; margin: 12px 0; padding: 10px; border: 0; border-radius: 10px;
    background: #002fa7; color: #fff; font: inherit; cursor: pointer; }
  button:disabled { opacity: 0.5; }
  ol { max-height: 60vh; margin: 12px 0; padding: 0; overflow: auto; list-style: none; }
  li { margin-bottom: 12px; padding-left: 12px; border-left: 3px solid #8a8a93; }
  li.working { border-color: #002fa7; animation: pulse 1s infinite alternate; }
  li b, li span { display: block; }
  small { color: #50535c; }
  @keyframes pulse { to { opacity: 0.5; } }
`;

function add(parent, tag, text) {
  const element = Object.assign(document.createElement(tag), { textContent: text });
  parent.append(element);
  return element;
}

function openItem(id) {
  (phone?.contentWindow ?? window).location.assign(`/items/${id}`);
}

const sample = async (name) => (await fetch(`/demo/samples/${name}.jpg`)).blob();

async function send(path, body) {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(path);
  return response.json();
}

async function upload(name) {
  const { id, url } = await send("/uploads");
  const body = new FormData();
  body.append("file", await sample(name), "photo.jpg");
  await fetch(url, { method: "POST", body });
  return id;
}

async function simulate() {
  const { id } = await send("/items/scan", { labels: [await upload(`${SAMPLE}-label`)] });
  await send(`/items/${id}/photos`, { upload_id: await upload(SAMPLE) });
  openItem(id);
}

function showPanel() {
  const host = document.createElement("div");
  host.className = phone ? "" : "floating";
  const root = host.attachShadow({ mode: "open" });
  add(root, "style", STYLE);
  const panel = add(root, "details", "");
  panel.open = !!phone || sessionStorage.getItem(OPEN) === "true";
  panel.ontoggle = () => {
    sessionStorage.setItem(OPEN, panel.open);
    const makeRoom = !phone && panel.open && innerWidth >= 1024;
    document.documentElement.style.paddingRight = makeRoom ? "336px" : "";
  };
  add(panel, "summary", "What’s happening");
  const start = add(panel, "button", "Simulate a box");
  const name = add(panel, "b", "");
  const list = add(panel, "ol", "");
  const note = add(panel, "small", "");
  const explain = "Scripted. No real Claude or lookup site is used.";
  note.textContent = explain;
  let shown;

  start.onclick = async () => {
    start.disabled = true;
    note.textContent = explain;
    await simulate().catch(() => (note.textContent = "Couldn’t start. Is the test app running?"));
    start.disabled = false;
  };

  const refresh = async () => {
    if (!panel.open) return;
    const text = await fetch("/activity").then((response) => response.text(), () => shown);
    if (!text || text === shown) return;
    shown = text;
    const activity = JSON.parse(text);
    name.textContent = activity.name ?? "";
    list.replaceChildren();
    for (const { who, doing, result } of activity.steps) {
      const row = add(list, "li", "");
      row.className = result ? "" : "working";
      add(row, "b", who);
      add(row, "span", doing);
      add(row, "small", result ?? "Working…");
    }
    list.scrollTop = list.scrollHeight;
  };
  setInterval(refresh, POLL_MS);
  if (phone) document.body.append(host);
  else document.documentElement.append(host);
}

if (window.parent === window) {
  if (document.readyState === "complete") showPanel();
  else window.addEventListener("load", showPanel);
}
