/* Phish-Mark-ML — Frontend Configuration
   Single source of truth for the backend API URL.
   Supports optional ?api=https://... override (saved in localStorage) when the
   static frontend is hosted on Vercel separately from the Python ML backend. */
const API_BASE_URL = (function () {
    if (typeof window !== "undefined") {
        try {
            const params = new URLSearchParams(window.location.search);
            const paramApi = params.get("api");
            if (paramApi) {
                const parsed = new URL(paramApi);
                if (parsed.protocol === "http:" || parsed.protocol === "https:") {
                    const clean = parsed.origin;
                    window.localStorage.setItem("phishmark_api_url", clean);
                    return clean;
                }
            }
            const storedApi = window.localStorage.getItem("phishmark_api_url");
            if (storedApi) {
                const parsed = new URL(storedApi);
                if (parsed.protocol === "http:" || parsed.protocol === "https:") {
                    return parsed.origin;
                }
            }
        } catch (e) { /* ignore invalid override */ }

        if (window.location && window.location.protocol.startsWith("http")) {
            const port = window.location.port;
            if (port === "8080" || port === "5500" || port === "3000") {
                return window.location.protocol + "//" + window.location.hostname + ":8000";
            }
            return window.location.origin;
        }
    }
    return "http://127.0.0.1:8000";
})();
const SCAN_TIMEOUT_MS = 20000;
