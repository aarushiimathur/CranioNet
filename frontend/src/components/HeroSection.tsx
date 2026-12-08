import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ArrowRight } from "lucide-react";

const HeroSection = () => (
  <section className="relative overflow-hidden py-20 md:py-32">
    {/* Subtle gradient background */}
    <div className="absolute inset-0 -z-10">
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[600px] rounded-full bg-primary/5 blur-3xl" />
      <div className="absolute bottom-0 right-0 w-[400px] h-[400px] rounded-full bg-gold/5 blur-3xl" />
    </div>

    <div className="container mx-auto px-4 text-center max-w-4xl">
      <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-4 py-1.5 text-xs font-medium text-primary mb-6">
        <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse-soft" />
        AI-Powered Forensic Analysis
      </div>

      <h1 className="font-display text-3xl sm:text-4xl md:text-5xl font-bold leading-tight tracking-tight mb-6">
        An AI enabled Multi-View Multi-Stream Framework for{" "}
        <span className="text-primary">Forensic Skull Profiling</span>{" "}
        under Simulated Archaeological Damage
      </h1>

      <p className="text-lg text-muted-foreground max-w-2xl mx-auto mb-10 leading-relaxed">
        Upload 3D skull scans, detect landmarks automatically, and receive multi-view morphological analysis powered by deep learning fusion models.
      </p>

      <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
        <Button asChild variant="hero" size="lg" className="text-base px-8">
          <Link to="/upload">
            Upload Scan
            <ArrowRight className="ml-2 h-4 w-4" />
          </Link>
        </Button>
        <Button asChild variant="outline" size="lg" className="text-base">
          <Link to="/scans">View Past Scans</Link>
        </Button>
      </div>
    </div>
  </section>
);

export default HeroSection;
