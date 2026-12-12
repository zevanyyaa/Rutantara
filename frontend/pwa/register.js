if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("/sw.js").catch((error) => {
    console.warn("Service worker Rutantara gagal didaftarkan.", error);
  });
}
