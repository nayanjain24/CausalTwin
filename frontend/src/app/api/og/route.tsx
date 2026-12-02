import { siteConfig } from "@/config/site";
import { ImageResponse } from "next/og";

export const runtime = "nodejs";

export const revalidate = 86400; // 24 hours

const OG_WIDTH = 1600;
const OG_HEIGHT = 900;

const loadGoogleFont = async (
  family: string,
  weight: number,
  text: string,
) => {
  const url = `https://fonts.googleapis.com/css2?family=${family}:wght@${weight}&text=${encodeURIComponent(
    text,
  )}`;
  const css = await (await fetch(url)).text();
  const resource = css.match(
    /src:\s*url\(([^)]+)\)\s*format\('(opentype|truetype)'\)/,
  );

  if (!resource) {
    throw new Error(`Unable to resolve Google Font: ${family} ${weight}`);
  }

  const fontResponse = await fetch(resource[1]);
  if (!fontResponse.ok) {
    throw new Error(
      `Failed to download font ${family} ${weight}: ${fontResponse.status}`,
    );
  }

  return await fontResponse.arrayBuffer();
};

export async function GET(request: Request) {
  // Read searchParams outside try/catch so Next.js can bail out of
  // static prerendering without the dynamic-usage signal being swallowed.
  const { searchParams } = new URL(request.url);
  const title = (searchParams.get("title") || siteConfig.name).slice(0, 200);
  const collection = (searchParams.get("collection") || "").slice(0, 80);

  try {
    const characters = `${title}${collection}${siteConfig.name}frontpedia.com`;

    const [latoBold, latoRegular, libreBaskervilleBold] = await Promise.all([
      loadGoogleFont("Lato", 700, characters),
      loadGoogleFont("Lato", 400, characters),
      loadGoogleFont("Libre Baskerville", 700, characters),
    ]);

    return new ImageResponse(
      (
        <div
          style={{
            height: "100%",
            width: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            backgroundColor: "#f8fafc",
            backgroundImage:
              "radial-gradient(circle at 18% 22%, rgba(15, 23, 42, 0.05), transparent 45%), radial-gradient(circle at 82% 78%, rgba(15, 23, 42, 0.02), transparent 85%)",
            padding: "96px 88px",
            fontFamily: "Lato, sans-serif",
            textWrap: "balance",
          }}
        >
          {collection ? (
            <div
              style={{
                fontSize: 28,
                color: "#475569",
                textTransform: "uppercase",
                letterSpacing: "0.32em",
              }}
            >
              {collection}
            </div>
          ) : (
            <div style={{ height: 28 }} />
          )}

          <div
            style={{
              display: "flex",
              fontSize: title.length > 80 ? 72 : 96,
              fontWeight: 700,
              color: "#0f172a",
              letterSpacing: "-0.01em",
              textWrap: "balance",
              lineHeight: 1.2,
            }}
          >
            {title}
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              width: "100%",
              fontSize: 32,
              color: "#0f172a",
            }}
          >
            <div style={{ fontWeight: 700, fontFamily: "Libre Baskerville" }}>{siteConfig.name}</div>
            <div style={{ color: "#64748b", fontWeight: 400 }}>
              frontpedia.com
            </div>
          </div>
        </div>
      ),
      {
        width: OG_WIDTH,
        height: OG_HEIGHT,
        fonts: [
          {
            name: "Lato",
            data: latoRegular,
            style: "normal",
            weight: 400,
          },
          {
            name: "Lato",
            data: latoBold,
            style: "normal",
            weight: 700,
          },
          {
            name: "Libre Baskerville",
            data: libreBaskervilleBold,
            style: "normal",
            weight: 700,
          },
        ],
        headers: {
          "Cache-Control":
            "public, max-age=31536000, s-maxage=31536000, immutable",
        },
      },
    );
  } catch (error) {
    console.error("Failed to generate OG image", error);
    return new Response("Failed to generate image", { status: 500 });
  }
}
