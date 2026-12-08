import { Check, Loader2, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ProcessingStage } from "@/data/mockData";

interface Props {
  stages: ProcessingStage[];
}

const statusDot = (s: ProcessingStage["status"]) => {
  switch (s) {
    case "completed":
      return <div className="h-5 w-5 rounded-full bg-green-500 flex items-center justify-center"><Check className="h-3 w-3 text-white" /></div>;
    case "active":
      return <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center animate-pulse"><Loader2 className="h-3 w-3 text-primary-foreground animate-spin" /></div>;
    case "error":
      return <div className="h-5 w-5 rounded-full bg-destructive flex items-center justify-center"><AlertCircle className="h-3 w-3 text-white" /></div>;
    default:
      return <div className="h-5 w-5 rounded-full bg-muted border-2 border-border" />;
  }
};

// Compact horizontal pipeline tracker
const ProcessingTimeline = ({ stages }: Props) => {
  const completed = stages.filter(s => s.status === "completed").length;
  const progress = Math.round((completed / stages.length) * 100);

  return (
    <div className="space-y-3">
      {/* Progress bar */}
      <div className="flex items-center gap-3">
        <div className="flex-1 h-2 rounded-full bg-muted overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-primary to-gold transition-all duration-700"
            style={{ width: `${progress}%` }}
          />
        </div>
        <span className="text-xs font-bold tabular-nums text-muted-foreground">{completed}/{stages.length}</span>
      </div>
      {/* Compact stage grid */}
      <div className="grid grid-cols-5 gap-1.5">
        {stages.map((stage) => (
          <div key={stage.id} className="flex flex-col items-center gap-1">
            {statusDot(stage.status)}
            <span className={cn(
              "text-[10px] text-center leading-tight font-medium",
              stage.status === "completed" ? "text-foreground" : stage.status === "active" ? "text-primary" : "text-muted-foreground"
            )}>
              {stage.label.replace(" Complete", "")}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

export default ProcessingTimeline;
