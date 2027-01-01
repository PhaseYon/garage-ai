import type { MetadataRoute } from "next";

const icon = { src: "/apple-icon.png", sizes: "512x512", type: "image/png" };

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/boxes",
    name: "Garage AI",
    short_name: "Garage AI",
    description: "Scan a box and get a priced eBay listing.",
    start_url: "/boxes",
    scope: "/",
    display: "standalone",
    background_color: "#ffffff",
    theme_color: "#ffffff",
    icons: [
      { ...icon, purpose: "any" },
      { ...icon, purpose: "maskable" },
    ],
    shortcuts: [{ name: "Scan a box", url: "/scan" }],
  };
}
