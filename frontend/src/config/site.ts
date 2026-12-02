export type SiteConfig = typeof siteConfig;

const FALLBACK_SITE_URL = "http://localhost:3000";

const resolveFeatureFlag = (
  value: string | undefined,
  defaultValue: boolean
) => {
  if (value === undefined) {
    return defaultValue;
  }

  return value === "true";
};

const resolveSiteUrl = () => {
  const url =
    process.env.NEXT_PUBLIC_BASE_URL ??
    process.env.NEXT_PUBLIC_APP_URL ??
    FALLBACK_SITE_URL;

  try {
    return new URL(url).toString();
  } catch {
    return FALLBACK_SITE_URL;
  }
};

export const isEmailListEnabled = resolveFeatureFlag(
  process.env.NEXT_PUBLIC_EMAIL_LIST_ENABLED,
  false
);

export const isSubmitContentEnabled = resolveFeatureFlag(
  process.env.NEXT_PUBLIC_SUBMIT_CONTENT_ENABLED,
  false
);

export const siteConfig = {
  name: "CausalTwin",
  tagline: "Discover Why Systems Fail.",
  description:
    "Industrial causal AI platform for root-cause discovery, structural causal modeling, do-operator intervention simulation, and unit-level counterfactual analysis.",
  creator: {
    name: "CausalTwin Team (SpectoV SNH'26)",
    handle: "@nayanjain24",
    url: "https://github.com/nayanjain24/CausalTwin",
  },
  locale: "en_US",
  keywords: [
    "causal inference",
    "industrial AI",
    "root cause analysis",
    "structural causal models",
    "PC-Stable discovery",
    "do-operator interventions",
    "counterfactual reasoning",
    "CausalTwin",
  ],
  mainNav: [
    { title: "Overview", href: "/" },
    { title: "Methodology", href: "/methodology" },
    { title: "Architecture", href: "/architecture" },
    { title: "Docs", href: "/docs" },
    { title: "Live Demo", href: "/demo" },
  ],
  url: resolveSiteUrl(),
  links: {
    github: "https://github.com/nayanjain24/CausalTwin",
    studio: "/studio",
    demo: "/demo",
    docs: "/docs",
  },
  features: {
    emailList: isEmailListEnabled,
    submitContent: isSubmitContentEnabled,
  },
};
