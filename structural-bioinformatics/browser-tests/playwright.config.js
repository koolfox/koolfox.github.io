import { defineConfig } from "@playwright/test";

export default defineConfig({
    testDir: ".",
    testMatch: ["isolation.spec.js", "research.spec.js", "course.spec.js", "course-reader.spec.js", "structural-lab.spec.js", "code-workbench.spec.js", "docked-viewer.spec.js", "course-slides.spec.js", "bioml-review.spec.js", "research-teaser.spec.js"],
    fullyParallel: true,
    reporter: "list",
    use: {
        baseURL: process.env.RESEARCH_BASE_URL || "http://127.0.0.1:8000",
        browserName: "chromium",
        launchOptions: { args: ["--enable-unsafe-swiftshader"] },
        trace: "retain-on-failure",
    },
});
