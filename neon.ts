import { defineConfig } from "@neon/config/v1";

// Every Neon branch includes Postgres. Only manage CommerceIQ's private bucket.
export default defineConfig({
  buckets: { uploads: { access: "private" } }
});
