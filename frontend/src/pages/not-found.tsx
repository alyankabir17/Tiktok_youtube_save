import { Link } from "wouter";
import { WaveStage } from "@/components/three/WaveStage";
import { Button } from "@/components/ui/button";
import { Seo } from "@/components/seo/Seo";

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 md:px-6 md:py-14">
      <Seo title="Page not found — VideoSave" description="This page doesn't exist." />
      <div data-wave-area className="panel overflow-hidden">
        <WaveStage className="h-[200px] md:h-[260px]" />
        <div className="p-5 pt-0 md:p-9 md:pt-0">
          <h1 className="text-[30px] font-bold leading-tight md:text-[40px]">This page doesn't exist.</h1>
          <p className="mt-2 text-muted-foreground">The link may be old or mistyped. Try the homepage instead.</p>
          <Button asChild size="lg" className="mt-6"><Link href="/">Back to VideoSave</Link></Button>
        </div>
      </div>
    </div>
  );
}
