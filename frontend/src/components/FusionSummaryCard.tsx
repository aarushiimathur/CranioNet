import ConfidenceBar from "./ConfidenceBar";
import { Badge } from "@/components/ui/badge";
import type { FusionItem } from "@/data/mockData";

interface Props {
  items: FusionItem[];
}

const getBadgeColor = (c: number) => {
  if (c >= 0.9) return "bg-green-500/15 text-green-700 dark:text-green-400 border-green-500/30";
  if (c >= 0.8) return "bg-gold/15 text-gold-foreground border-gold/30";
  return "bg-primary/15 text-primary border-primary/30";
};

const FusionSummaryCard = ({ items }: Props) => (
  <div className="rounded-2xl border-2 border-gold/40 bg-card gold-glow overflow-hidden">
    <div className="px-6 py-5 border-b border-gold/20 bg-gold/5">
      <div className="flex items-center gap-2">
        <div className="h-2 w-2 rounded-full bg-gold animate-pulse-soft" />
        <h3 className="font-display text-xl font-bold">Fusion Analysis — Combined Summary</h3>
      </div>
      <p className="text-sm text-muted-foreground mt-1">Multi-view fused structural classification results</p>
    </div>
    <div className="grid gap-0 divide-y divide-border">
      {items.map((item) => (
        <div key={item.name} className="px-6 py-5 hover:bg-gold/5 transition-colors">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
            <span className="font-display font-semibold">{item.name}</span>
            <div className="flex items-center gap-2">
              <Badge className={`border text-sm font-bold px-3 py-1 ${getBadgeColor(item.confidence)}`}>{item.predictedLabel}</Badge>
              <span className="text-xs font-bold tabular-nums text-gold">{Math.round(item.confidence * 100)}%</span>
            </div>
          </div>
          <p className="text-xs text-muted-foreground mb-3">{item.helperText}</p>
          <ConfidenceBar value={item.confidence} />
        </div>
      ))}
    </div>
  </div>
);

export default FusionSummaryCard;
