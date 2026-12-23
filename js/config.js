/* Phish-Mark-ML — Frontend Configuration
   Single source of truth for the backend API URL.
   Uses same-origin automatically in unified production deployments, and falls back
   to port 8000 when served from a separate local dev server or file://. */
const API_BASE_URL = (function () {
    if (typeof window !== "undefined" && window.location && window.location.protocol.startsWith("http")) {
        const port = window.location.port;
        if (port === "8080" || port === "5500" || port === "3000") {
            return window.location.protocol + "//" + window.location.hostname + ":8000";
        }
        return window.location.origin;
    }
    return "http://127.0.0.1:8000";
})();
const SCAN_TIMEOUT_MS = 20000;
