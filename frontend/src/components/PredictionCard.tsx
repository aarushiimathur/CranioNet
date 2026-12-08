import ConfidenceBar from "./ConfidenceBar";
import { Badge } from "@/components/ui/badge";
import type { PredictionItem } from "@/data/mockData";

interface Props {
  title: string;
  subtitle: string;
  items: PredictionItem[];
  accentClass?: string;
}

const PredictionCard = ({ title, subtitle, items, accentClass = "border-l-primary" }: Props) => (
  <div className={`rounded-2xl border border-border bg-card premium-shadow overflow-hidden border-l-4 ${accentClass}`}>
    <div className="p-5 pb-3">
      <h3 className="font-display text-lg font-semibold">{title}</h3>
      <p className="text-xs text-muted-foreground mt-0.5">{subtitle}</p>
    </div>
    <div className="divide-y divide-border">
      {items.map((item) => (
        <div key={item.name} className="px-5 py-4 hover:bg-muted/30 transition-colors">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-sm font-medium">{item.name}</span>
            <Badge className="text-sm font-bold px-3 py-1 bg-primary/15 text-primary border border-primary/30 hover:bg-primary/20">
              {item.predictedLabel}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground mb-2">{item.description}</p>
          <ConfidenceBar value={item.confidence} />
        </div>
      ))}
    </div>
  </div>
);

export default PredictionCard;
