export function SeverityBadge({ severity }: { severity: string }) {
  return (
    <span className="rounded-full bg-white/80 px-2 py-1 text-xs capitalize text-slate-700">
      {severity.replaceAll("_", " ")}
    </span>
  );
}
