import { bindings, defineConfig, defineWorker } from "cf/config";

export default defineConfig({
  accountId: "942acab60b7dab48b2565621c67eec0f",
  worker: defineWorker({
    name: "transferiq",
    entrypoint: "vinext/server/fetch-handler",
    compatibilityDate: "2026-12-07",
    observability: {
      enabled: true,
      logs: {
        enabled: true,
      },
    },
    assets: {
      htmlHandling: "none",
      notFoundHandling: "none",
      runWorkerFirst: ["/*", "!/_next/static/*", "!/*/_next/static/*"],
    },
    env: {
      ASSETS: bindings.assets(),
    },
  }),
});
