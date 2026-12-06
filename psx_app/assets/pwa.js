// Install + notification helpers (loaded automatically by Dash from /assets).
(function () {
  var isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
              (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  var standalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {});
    });
  }

  window.psxNotify = function (title, body) {
    var opts = { body: body, icon: "/assets/icon-192.png", badge: "/assets/icon-192.png" };
    if ("serviceWorker" in navigator && navigator.serviceWorker.controller) {
      navigator.serviceWorker.ready.then(function (reg) { reg.showNotification(title, opts); });
    } else {
      try { new Notification(title, opts); } catch (e) {}
    }
  };

  window.psxEnableAlerts = function () {
    if (isIOS && !standalone) {
      alert("On iPhone, alerts only work in the installed app.\n\n" +
            "1. Tap the Share button (square with arrow) in Safari\n" +
            "2. Choose \"Add to Home Screen\"\n" +
            "3. Open PSX Pulse from your Home Screen and tap Enable alerts again.");
      return;
    }
    if (!("Notification" in window)) { alert("This browser does not support notifications."); return; }
    Notification.requestPermission().then(function (p) {
      if (p === "granted") window.psxNotify("PSX Pulse", "Alerts are on. You'll be told about new buy/sell signals.");
    });
  };

  // One-time "install me" tip for iPhone Safari users.
  function showTip() {
    var el = document.getElementById("install-tip");
    if (!el) return setTimeout(showTip, 500);
    if (!isIOS || standalone || localStorage.getItem("psxTipClosed") || el.dataset.done) return;
    el.dataset.done = "1";
    el.innerHTML = '<span>📲 Install on your iPhone: tap <b>Share</b> <span class="share-ico">⬆︎</span> then ' +
                   '<b>Add to Home Screen</b>.</span><button aria-label="Close">✕</button>';
    el.style.display = "flex";
    el.querySelector("button").onclick = function () {
      el.style.display = "none"; localStorage.setItem("psxTipClosed", "1");
    };
  }
  document.addEventListener("DOMContentLoaded", showTip);
  setTimeout(showTip, 1500);
})();
