// src/components/ScanHistoryList.tsx
// Updated: accepts onDelete and onRowClick from ScansPage

import { Eye, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ScanRecord } from "@/data/mockData";

interface Props {
  scans: ScanRecord[];
  onDelete?: (id: string) => void;
  onRowClick?: (scan: ScanRecord) => void;
}

const statusBadge = (s: ScanRecord["status"]) => {
  const map: Record<string, string> = {
    completed:  "bg-green-500/15 text-green-700 dark:text-green-400 border-green-500/30",
    processing: "bg-primary/15 text-primary border-primary/30",
    failed:     "bg-destructive/15 text-destructive border-destructive/30",
    pending:    "bg-muted text-muted-foreground border-border",
  };
  return map[s] ?? map.pending;
};

const ScanHistoryList = ({ scans, onDelete, onRowClick }: Props) => (
  <div className="rounded-2xl border border-border bg-card premium-shadow overflow-hidden">

    {/* Desktop table */}
    <div className="hidden md:block overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-muted/40 text-left">
            <th className="px-5 py-3 font-semibold text-muted-foreground">Scan ID</th>
            <th className="px-5 py-3 font-semibold text-muted-foreground">File Name</th>
            <th className="px-5 py-3 font-semibold text-muted-foreground">Date</th>
            <th className="px-5 py-3 font-semibold text-muted-foreground">Status</th>
            <th className="px-5 py-3 font-semibold text-muted-foreground text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {scans.length === 0 && (
            <tr>
              <td colSpan={5} className="px-5 py-12 text-center text-muted-foreground">
                No scans yet — upload your first skull scan.
              </td>
            </tr>
          )}
          {scans.map((s) => (
            <tr
              key={s.id}
              onClick={() => onRowClick?.(s)}
              className="hover:bg-muted/20 transition-colors cursor-pointer"
            >
              <td className="px-5 py-4 font-mono text-xs">{s.id.slice(0, 8)}...</td>
              <td className="px-5 py-4 font-medium">{s.name}</td>
              <td className="px-5 py-4 text-muted-foreground">{s.date}</td>
              <td className="px-5 py-4">
                <Badge className={`border capitalize ${statusBadge(s.status)}`}>
                  {s.status}
                </Badge>
              </td>
              <td className="px-5 py-4 text-right" onClick={(e) => e.stopPropagation()}>
                <div className="flex items-center justify-end gap-1">
                  <Button
                    variant="ghost" size="sm"
                    onClick={() => onRowClick?.(s)}
                    disabled={s.status !== "completed"}
                  >
                    <Eye className="h-4 w-4 mr-1" /> View
                  </Button>
                  <Button
                    variant="ghost" size="sm"
                    className="text-destructive hover:text-destructive"
                    onClick={() => onDelete?.(s.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    {/* Mobile cards */}
    <div className="md:hidden divide-y divide-border">
      {scans.map((s) => (
        <div key={s.id} className="p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs text-muted-foreground">{s.id.slice(0, 8)}...</span>
            <Badge className={`border capitalize ${statusBadge(s.status)}`}>{s.status}</Badge>
          </div>
          <p className="font-medium text-sm">{s.name}</p>
          <p className="text-xs text-muted-foreground">{s.date}</p>
          <div className="flex gap-2 pt-1">
            <Button
              variant="outline" size="sm" className="flex-1"
              disabled={s.status !== "completed"}
              onClick={() => onRowClick?.(s)}
            >
              <Eye className="h-3.5 w-3.5 mr-1" /> Results
            </Button>
            <Button
              variant="outline" size="sm"
              className="text-destructive border-destructive/30"
              onClick={() => onDelete?.(s.id)}
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      ))}
    </div>
  </div>
);

export default ScanHistoryList;
