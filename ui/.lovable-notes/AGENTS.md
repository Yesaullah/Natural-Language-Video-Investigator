<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `add_connector` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Project rules
- All API access goes through `src/api/client.ts`; mock vs real is switched only there via `VITE_USE_MOCK` (default on) and `VITE_API_BASE`. Why: swapping to the real backend must change nothing else.
- No backend, auth, database or Lovable Cloud in this app; it is a static client of an external JSON API. Why: hard requirement from the user.
- Mock fixtures, dev scenarios and generated placeholder media live in `src/api/mock.ts`. Why: keeps synthetic data isolated from UI.
- Page body lives in `src/components/InvestigatorPage.tsx`, rendered by `src/routes/index.tsx` (no `src/pages`; TanStack file routes). Why: stack forbids src/pages.
- One shared player (`src/components/Player.tsx`) plays moments and auto-stops at end_s via requestVideoFrameCallback with timeupdate/rAF fallback. Why: only one moment plays at a time.
- Results render in API order, never re-sorted or hidden; never show probabilities or percentages. Why: evidence-forward product rule.
