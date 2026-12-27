const AIM_MS = 1000;
const phone = document.querySelector("iframe");
const list = document.querySelector("#boxes");
const reset = document.querySelector("#reset");
let aiming;

function show(upc, button) {
  clearTimeout(aiming);
  window.box = undefined;
  aiming = setTimeout(() => (window.box = upc), AIM_MS);
  for (const other of list.children) other.ariaPressed = other === button;
  if (phone.contentWindow.location.pathname !== "/scan") {
    phone.contentDocument.querySelector('nav a[href="/scan"]').click();
  }
}

for (const { upc, title, note } of await (await fetch("/demo/boxes.json")).json()) {
  const button = document.createElement("button");
  button.innerHTML = `<img src="/demo/samples/${upc}.jpg" alt=""><span>${title}<small>${note}</small></span>`;
  button.ariaPressed = false;
  button.onclick = () => show(upc, button);
  list.append(button);
}

reset.onclick = async () => {
  if (!confirm("Delete all test items, exports and settings?")) return;
  const done = await fetch("/reset", { method: "POST" }).then(({ ok }) => ok, () => false);
  if (done) location.reload();
  else document.querySelector("#error").textContent = "Couldn’t reset. Is the test app running?";
};
