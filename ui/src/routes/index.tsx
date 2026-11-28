import { createFileRoute } from "@tanstack/react-router";
import { InvestigatorPage } from "@/components/InvestigatorPage";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Video Investigator" },
      { name: "description", content: "Ask a question about a video and see the best matching moments with evidence." },
      { property: "og:title", content: "Video Investigator" },
      { property: "og:description", content: "Ask a question about a video and see the best matching moments with evidence." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Index,
});

function Index() {
  return <InvestigatorPage />;
}
