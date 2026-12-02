import { siteConfig } from "@/config/site";
import { absoluteUrl } from "@/lib/utils";

const getCloudinaryPoster = (videoUrl: string) =>
  videoUrl
    .replace("/upload", "/upload/c_fit,h_630,w_1200")
    .replace(/\.mp4(\?.*)?$/i, ".jpg$1");

export const getSiteOrigin = () => new URL(siteConfig.url).origin;

export const getGeneratedOgImagePath = (
  post?: {
    title?: string;
    collection?: string;
  } | null,
) => {
  const params = new URLSearchParams();
  if (post?.title) params.set("title", post.title);
  if (post?.collection) params.set("collection", post.collection);
  const query = params.toString();
  return query ? `/api/og?${query}` : "/api/og";
};

export const getSeoImageUrl = (
  post?: {
    title?: string;
    collection?: string;
    coverImage?: string;
    videoCover?: string;
  } | null,
) => {
  if (post?.videoCover) {
    return getCloudinaryPoster(post.videoCover);
  }

  if (post?.coverImage) {
    return absoluteUrl(post.coverImage);
  }

  return absoluteUrl(getGeneratedOgImagePath(post));
};
