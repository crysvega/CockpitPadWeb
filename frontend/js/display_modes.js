/* CockpitPad Web display modes for MyRig XR. Runs before first paint. */
(() => {
  "use strict";
  const STORAGE_KEY = "cockpitpad_cam_mode_v1";
  const root = document.documentElement;
  const params = new URLSearchParams(window.location.search);
  const camParam = params.get("cam");
  const vrParam = (params.get("vr") || "").toLowerCase();
  root.dataset.vr = vrParam === "1" || vrParam === "true" ? "1" : "0";
  root.dataset.transparentBg = params.get("bg") === "transparent" ? "1" : "0";

  function save(enabled) {
    try {
      window.localStorage.setItem(STORAGE_KEY, enabled ? "1" : "0");
    } catch (_) {
      // The current page still supports CAM mode when storage is unavailable.
    }
  }

  let enabled = false;
  try {
    enabled = window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch (_) {
    // Use the default display mode.
  }
  if (camParam === "1" || camParam === "0") {
    enabled = camParam === "1";
    save(enabled);
  }

  function render() {
    root.dataset.cam = enabled ? "1" : "0";
    const button = document.getElementById("cam-toggle");
    if (button) {
      button.classList.toggle("active", enabled);
      button.setAttribute("aria-pressed", String(enabled));
      button.title = enabled
        ? "Disable high-contrast webcam mode"
        : "Enable high-contrast webcam mode";
    }
    const theme = document.querySelector('meta[name="theme-color"]');
    if (theme) theme.setAttribute("content", enabled ? "#000000" : "#12161c");
  }

  render();

  function bind() {
    render();
    const button = document.getElementById("cam-toggle");
    if (!button) return;
    button.addEventListener("click", () => {
      enabled = !enabled;
      save(enabled);
      render();
      // Keep a shared URL consistent with the user's latest toggle.
      try {
        const url = new URL(window.location.href);
        if (url.searchParams.has("cam")) {
          url.searchParams.set("cam", enabled ? "1" : "0");
          window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
        }
      } catch (_) {
        // The saved preference remains valid.
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind, { once: true });
  } else {
    bind();
  }
})();
