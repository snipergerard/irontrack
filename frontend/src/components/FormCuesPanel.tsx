import { BookOpen, ChevronDown, ChevronUp } from "lucide-react";
import { useState } from "react";

export function FormCuesPanel({
  cues,
  defaultOpen = false,
}: {
  cues: string[];
  defaultOpen?: boolean;
}): React.JSX.Element | null {
  const [open, setOpen] = useState<boolean>(defaultOpen);

  if (cues.length === 0) {
    return null;
  }

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/70">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full min-h-[44px] items-center justify-between gap-2 px-3.5 py-2 text-left text-xs font-semibold text-zinc-300 hover:text-zinc-100"
      >
        <span className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-emerald-400" />
          Form Cues ({cues.length})
        </span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <ul className="space-y-1.5 border-t border-zinc-800 px-3.5 py-3 text-xs text-zinc-300">
          {cues.map((cue, index) => (
            <li key={`${index}-${cue.slice(0, 16)}`} className="flex items-start gap-2 leading-relaxed">
              <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
              <span>{cue}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
