import { createEnv } from "@t3-oss/env-nextjs";
import { z } from "zod";

export const env = createEnv({
  server: {
    NODE_ENV: z.enum(["development", "test", "production"]),
    OUTSTATIC_API_KEY: z.string().optional(),
    OST_GITHUB_ID: z.string().optional(),
    OST_GITHUB_SECRET: z.string().optional(),
    RESEND_API_KEY: z.string().optional(),
    RESEND_SEGMENT_ID: z.string().optional(),
    OWNER_EMAIL: z.email().optional(),
    FROM_EMAIL: z.email().optional(),
  },
  client: {
    NEXT_PUBLIC_CAUSALTWIN_API_URL: z.string().optional(),
    NEXT_PUBLIC_EMAIL_LIST_ENABLED: z.enum(["true", "false"]).optional(),
    NEXT_PUBLIC_SUBMIT_CONTENT_ENABLED: z
      .enum(["true", "false"])
      .optional(),
    NEXT_PUBLIC_UMAMI_WEBSITE_ID: z.string().optional(),
    NEXT_PUBLIC_UMAMI_HOST: z.string().optional(),
    NEXT_PUBLIC_UMAMI_HOST_URL: z.string().optional(),
    NEXT_PUBLIC_UMAMI_DISABLE_LOCALHOST_TRACKING: z.string().optional(),
  },
  runtimeEnv: {
    NEXT_PUBLIC_CAUSALTWIN_API_URL: process.env.NEXT_PUBLIC_CAUSALTWIN_API_URL,
    OUTSTATIC_API_KEY: process.env.OUTSTATIC_API_KEY,
    OST_GITHUB_ID: process.env.OST_GITHUB_ID,
    OST_GITHUB_SECRET: process.env.OST_GITHUB_SECRET,
    OST_TOKEN_SECRET: process.env.OST_TOKEN_SECRET,
    NODE_ENV: process.env.NODE_ENV,
    NEXT_PUBLIC_EMAIL_LIST_ENABLED:
      process.env.NEXT_PUBLIC_EMAIL_LIST_ENABLED,
    NEXT_PUBLIC_SUBMIT_CONTENT_ENABLED:
      process.env.NEXT_PUBLIC_SUBMIT_CONTENT_ENABLED,
    RESEND_API_KEY: process.env.RESEND_API_KEY,
    RESEND_SEGMENT_ID: process.env.RESEND_SEGMENT_ID,
    OWNER_EMAIL: process.env.OWNER_EMAIL,
    FROM_EMAIL: process.env.FROM_EMAIL,
    NEXT_PUBLIC_UMAMI_WEBSITE_ID: process.env.NEXT_PUBLIC_UMAMI_WEBSITE_ID,
    NEXT_PUBLIC_UMAMI_HOST: process.env.NEXT_PUBLIC_UMAMI_HOST,
    NEXT_PUBLIC_UMAMI_HOST_URL: process.env.NEXT_PUBLIC_UMAMI_HOST_URL,
    NEXT_PUBLIC_UMAMI_DISABLE_LOCALHOST_TRACKING: process.env.NEXT_PUBLIC_UMAMI_DISABLE_LOCALHOST_TRACKING,
  },
});
