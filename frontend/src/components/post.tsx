import { PostType } from "@/@types/post";
import { mdxComponents } from "@/components/mdx/mdx-component";
import { mdxOptions } from "@/lib/mdx-server";
import { getGeneratedOgImagePath } from "@/lib/seo";
import { MDXRemote } from "next-mdx-remote-client/rsc";
import Image from "next/image";
import Link from "next/link";
import DateFormatter from "./date-formatter";
import { PostVideo } from "./post-video";
import { buttonVariants } from "./ui/button";
import { ArrowUpRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface PostProps {
  post: PostType;
  collection: string;
}

export const Post = ({ post, collection }: PostProps) => {
  return (
    <article className="flex flex-col gap-6 md:gap-12">
      <div
        data-post-hero
        className="relative bg-slate-50 bg-cover bg-center aspect-video rounded-md md:rounded-2xl overflow-hidden border-2 border-slate-900 z-0"
        style={{
          viewTransitionName: "post-media",
          backgroundImage: post?.videoCover
            ? `url(${post.videoCover
              .replace("/upload", "/upload/c_fit,h_36,w_36")
              .replace("mp4", "jpg")})`
            : "",
        }}
      >
        {post?.videoCover ? (
          <PostVideo src={post.videoCover} />
        ) : (
          <Image
            className="object-cover aspect-video border"
            src={post.coverImage || getGeneratedOgImagePath({ title: post.title, collection })}
            alt={`Cover image of ${post.title}`}
            width={1600}
            height={900}
            unoptimized={!post.coverImage}
          />
        )}
        {post.websiteUrl ? (
          <Link
            href={`${post.websiteUrl}?ref=frontpedia.com`}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Visit ${post.title}`}
          >
            <div
              className={buttonVariants({
                className:
                  "absolute bottom-2 right-2 md:hidden rounded-sm ring-2 ring-offset ring-white",
              })}
            >
              <ArrowUpRight aria-hidden="true" />
            </div>
            <span className="text-lg mr-2 font-bold text-zinc-700 before:content-[''] before:absolute before:top-0 before:left-0 before:right-0 before:bottom-0 before:w-full before:h-full" />
          </Link>
        ) : null}
      </div>
      <div className="flex flex-col gap-6 md:gap-12">
        <div className="flex flex-col border-b">
          <div className="w-full flex justify-between items-center">
            <h1 className="font-serif text-2xl font-bold md:text-4xl mb-2">
              {post.title}
            </h1>

            {post.websiteUrl ? (
              <div className="hidden lg:block">
                <Link
                  href={`${post.websiteUrl}?ref=frontpedia.com`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={buttonVariants()}
                >
                  Visit site
                </Link>
              </div>
            ) : null}
          </div>
          <div className="mb-6 text-slate-600 italic">
            Written on <DateFormatter dateString={post.publishedAt} /> by{" "}
            <span className="font-semibold not-italic">{post?.author?.name || ""}</span>
          </div>
        </div>
        <div className="max-w-2xl mx-auto w-full">
          {post?.content ? (
            <div className={cn("prose max-w-full", collection !== "posts" ? "md:prose-md lg:prose-xl" : "")}>
              <MDXRemote
                source={post.content}
                components={mdxComponents}
                options={mdxOptions}
              />
            </div>
          ) : null}
        </div>
      </div>
    </article>
  );
};
