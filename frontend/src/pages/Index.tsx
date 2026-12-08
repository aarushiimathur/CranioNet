import { Upload, Crosshair, Eye, Layers, Clock, Scan } from "lucide-react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import HeroSection from "@/components/HeroSection";
import FeatureCard from "@/components/FeatureCard";

const features = [
  { icon: Upload, title: "3D Skull Upload", description: "Upload STL, OBJ, or PLY skull scans directly from your workstation or field equipment." },
  { icon: Crosshair, title: "Automated Landmark Mapping", description: "Deep learning detects and maps cranial landmarks with sub-millimetre precision." },
  { icon: Eye, title: "Multi-View Cranial Analysis", description: "Frontal, lateral, jaw, and preservation views analysed independently for detailed profiling." },
  { icon: Layers, title: "Fusion-Based Predictions", description: "Multi-stream fusion combines all views into a unified, high-confidence classification." },
  { icon: Clock, title: "Scan History Tracking", description: "Persistent history of all uploaded scans with status tracking and result access." },
  { icon: Scan, title: "Real-Time Processing", description: "Live progress tracking of the backend pipeline from upload to final fusion." },
];

const personas = [
  {
    title: "Archaeologists",
    description: "Analyse skeletal remains from excavation sites with AI-assisted morphological classification. Assess preservation quality and structural features efficiently, even with damaged or fragmented specimens.",
    gradient: "from-sienna/10 to-gold/10",
  },
  {
    title: "Forensic Experts",
    description: "Leverage multi-view deep learning for objective cranial profiling. Generate reproducible structural analyses with quantified confidence scores for each classification output.",
    gradient: "from-navy/10 to-secondary/10",
  },
];

const Index = () => (
  <div className="flex min-h-screen flex-col">
    <Navbar />
    <main className="flex-1">
      <HeroSection />

      {/* Features */}
      <section className="py-20 bg-muted/30">
        <div className="container mx-auto px-4">
          <div className="text-center mb-12">
            <h2 className="font-display text-3xl font-bold mb-3">Platform Features</h2>
            <p className="text-muted-foreground max-w-lg mx-auto">End-to-end cranial analysis — from scan upload to multi-view fusion results.</p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 max-w-5xl mx-auto">
            {features.map((f, i) => (
              <FeatureCard key={f.title} icon={f.icon} title={f.title} description={f.description} delay={i * 80} />
            ))}
          </div>
        </div>
      </section>

      {/* Who We Serve */}
      <section className="py-20">
        <div className="container mx-auto px-4">
          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-2 rounded-full border border-gold/30 bg-gold/5 px-4 py-1.5 text-xs font-medium text-gold mb-4">
              Who We Serve
            </div>
            <h2 className="font-display text-3xl font-bold mb-3">Built for Professionals</h2>
            <p className="text-muted-foreground max-w-lg mx-auto">Designed for researchers and practitioners who demand precision and reproducibility.</p>
          </div>
          <div className="grid md:grid-cols-2 gap-8 max-w-4xl mx-auto">
            {personas.map((p) => (
              <div key={p.title} className={`rounded-2xl border border-border bg-gradient-to-br ${p.gradient} p-8 premium-shadow transition-all duration-300 hover:-translate-y-1`}>
                <h3 className="font-display text-xl font-bold mb-3">{p.title}</h3>
                <p className="text-sm text-muted-foreground leading-relaxed">{p.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </main>
    <Footer />
  </div>
);

export default Index;
