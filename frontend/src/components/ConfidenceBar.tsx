import { cn } from "@/lib/utils";

interface ConfidenceBarProps {
  value: number; // 0–1
  className?: string;
  showLabel?: boolean;
}

const getBarColor = (v: number) => {
  if (v >= 0.85) return "bg-green-500";
  if (v >= 0.7) return "bg-gold";
  if (v >= 0.5) return "bg-primary";
  return "bg-destructive";
};

const ConfidenceBar = ({ value, className, showLabel = true }: ConfidenceBarProps) => (
  <div className={cn("flex items-center gap-3", className)}>
    <div className="flex-1 h-2.5 rounded-full bg-muted overflow-hidden">
      <div
        className={cn("h-full rounded-full transition-all duration-700 ease-out", getBarColor(value))}
        style={{ width: `${Math.round(value * 100)}%` }}
      />
    </div>
    {showLabel && (
      <span className="text-xs font-semibold tabular-nums text-muted-foreground w-10 text-right">
        {Math.round(value * 100)}%
      </span>
    )}
  </div>
);

export default ConfidenceBar;
