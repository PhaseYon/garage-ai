const AIM_MS = 1000;
const phone = document.querySelector("iframe");
const list = document.querySelector("#boxes");
let aiming;

function show(id, button) {
  clearTimeout(aiming);
  window.box = undefined;
  aiming = setTimeout(() => (window.box = id), AIM_MS);
  for (const other of list.children) other.ariaPressed = other === button;
  if (!["/scan", "/box/labels"].includes(phone.contentWindow.location.pathname)) {
    phone.contentDocument.querySelector('nav a[href="/scan"]').click();
  }
}

for (const { id, title, note } of await (await fetch("/demo/boxes.json")).json()) {
  const button = document.createElement("button");
  button.innerHTML = `<img src="/demo/samples/${id}.jpg" alt=""><span>${title}<small>${note}</small></span>`;
  button.ariaPressed = false;
  button.onclick = () => show(id, button);
  list.append(button);
}
