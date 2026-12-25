import {defineConfig} from "@playwright/test";

export default defineConfig({
    testDir: "./tests",
    testMatch: "dashboard.spec.js",
    workers: 1,
    use: {
        baseURL: "https://urbanpulse-ai-digital-twin.vercel.app",
        browserName: "chromium"
    }
});
