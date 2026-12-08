import { Skull } from "lucide-react";

const Footer = () => (
  <footer className="border-t border-border bg-card/50 mt-auto">
    <div className="container mx-auto px-4 py-8">
      <div className="flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2 font-display font-bold text-lg">
          <Skull className="h-5 w-5 text-primary" />
          <span>CranioNet</span>
        </div>
        <p className="text-sm text-muted-foreground text-center">
          AI-Powered Multi-View Forensic Skull Profiling · Research Use Only
        </p>
        <p className="text-xs text-muted-foreground">© 2026 CranioNet. All rights reserved.</p>
      </div>
    </div>
  </footer>
);

export default Footer;
