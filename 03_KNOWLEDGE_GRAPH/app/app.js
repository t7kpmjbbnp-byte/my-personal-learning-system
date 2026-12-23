"use strict";
const validTabs = ["home", "library", "study", "progress"];
const tabs = [...document.querySelectorAll("[data-tab]")];
const panels = [...document.querySelectorAll("[data-panel]")];
const status = document.querySelector("[data-network]");

function selectTab(id) {
  const active = validTabs.includes(id) ? id : "home";
  for (const tab of tabs) {
    if (tab.dataset.tab === active) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  for (const panel of panels) panel.hidden = panel.dataset.panel !== active;
}

function syncRoute() { selectTab(location.hash.slice(1)); }
function syncNetwork() {
  const offline = !navigator.onLine;
  status.dataset.offline = String(offline);
  status.textContent = offline ? "Ngoại tuyến" : "Có kết nối";
}
window.addEventListener("hashchange", syncRoute);
window.addEventListener("online", syncNetwork);
window.addEventListener("offline", syncNetwork);
syncRoute();
syncNetwork();

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js", { scope: "./" }).catch(error => {
    console.warn("Không thể lưu giao diện ngoại tuyến:", error.message);
  });
}
