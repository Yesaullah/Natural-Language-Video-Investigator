import { ClientOnly, createFileRoute } from "@tanstack/react-router";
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
  wrapInSuspense: true,
  component: Index,
});

// LOCAL FIX (see LOCAL_CHANGES.md): the prerendered shell holds an empty Suspense boundary here.
// The router can finish loading this route while React is still hydrating, so the boundary and the
// empty first render must not depend on the load state (otherwise React error #418).
function Index() {
  return (
    <ClientOnly fallback={null}>
      <InvestigatorPage />
    </ClientOnly>
  );
}
