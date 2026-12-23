import { AlertTriangle, Loader2 } from "lucide-react";

export function LoadingSpinner({ label = "Loading..." }: { label?: string }): React.JSX.Element {
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3 text-zinc-400">
      <Loader2 className="h-6 w-6 animate-spin text-emerald-400" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function ErrorAlert({ message }: { message: string }): React.JSX.Element {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3.5 text-sm text-rose-200"
    >
      <AlertTriangle className="h-5 w-5 shrink-0 text-rose-400 mt-0.5" />
      <p className="leading-relaxed">{message}</p>
    </div>
  );
}

export function WarningBanner({
  title,
  message,
}: {
  title: string;
  message: string;
}): React.JSX.Element {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-sm text-amber-200"
    >
      <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
      <div className="space-y-0.5 min-w-0">
        <p className="font-semibold text-amber-300">{title}</p>
        <p className="text-amber-100/90 leading-relaxed">{message}</p>
      </div>
    </div>
  );
}
