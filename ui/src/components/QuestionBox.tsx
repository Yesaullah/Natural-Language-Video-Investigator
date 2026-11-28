import { Loader2, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function QuestionBox({ value, onChange, onSubmit, disabled, busy, placeholder }: { value: string; onChange: (v: string) => void; onSubmit: () => void; disabled: boolean; busy: boolean; placeholder: string }) {
  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (!disabled) onSubmit(); }}
      className="grid grid-cols-[minmax(0,1fr)_auto] gap-2"
      role="search"
    >
      <label htmlFor="question" className="sr-only">Your question about the video</label>
      <div className="relative">
        <Input id="question" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className="h-12 text-base" autoComplete="off" maxLength={500} />
        {value.length > 450 && (
          <span className="pointer-events-none absolute -bottom-5 right-1 font-mono text-xs tabular-nums text-muted-foreground" aria-live="polite">{value.length}/500</span>
        )}
      </div>
      <Button type="submit" size="lg" className="h-12 min-w-28" disabled={disabled}>
        {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Search className="h-4 w-4" aria-hidden />}
        {busy ? "Searching" : "Search"}
      </Button>
    </form>
  );
}
