'use client';

import { MotionConfig } from 'framer-motion';
import { useState } from 'react';
import ArchitectureSection from '@/components/ArchitectureSection';
import BenchmarkSection from '@/components/BenchmarkSection';
import Footer from '@/components/Footer';
import Hero from '@/components/Hero';
import LayerRail from '@/components/LayerRail';
import Navbar from '@/components/Navbar';
import RankDemo from '@/components/RankDemo';
import ScanDemo from '@/components/ScanDemo';
import TaxonomySection from '@/components/TaxonomySection';
import { LayerProvider } from '@/lib/layer';

export default function Home() {
  const [threatsCaught, setThreatsCaught] = useState(0);

  return (
    <LayerProvider>
      <MotionConfig reducedMotion="user">
        <Navbar threatsCaught={threatsCaught} />
        <main>
          <Hero />
          <TaxonomySection onThreatCaught={(n) => setThreatsCaught((v) => v + n)} />
          <ScanDemo />
          <RankDemo />
          <BenchmarkSection />
          <ArchitectureSection />
        </main>
        <Footer />
        <LayerRail />
      </MotionConfig>
    </LayerProvider>
  );
}
