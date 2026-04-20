import { useState } from "react";
import { toast } from "@/hooks/use-toast";
import ResumeUpload from "@/components/ResumeUpload";
import QuestionsDisplay from "@/components/QuestionsDisplay";
import { processResume, type ResumeQuestions } from "@/lib/api";
import { Sparkles, Zap, Shield, Award } from "lucide-react";

const Index = () => {
  const [isLoading, setIsLoading] = useState(false);
  const [questions, setQuestions] = useState<ResumeQuestions | null>(null);
  const [loadingStep, setLoadingStep] = useState<"uploading" | "generating" | null>(null);

  const handleUpload = async (file: File) => {
    setIsLoading(true);
    setQuestions(null);
    setLoadingStep("uploading");

    try {
      setLoadingStep("generating");
      const data = await processResume(file);
      setQuestions(data);
      toast({
        title: "✅ Questions Generated!",
        description: `${data.skills.length} skills analyzed with MNC-grade interview questions.`,
      });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to generate questions.";
      console.error(err);
      toast({
        title: "❌ Error",
        description: message,
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
      setLoadingStep(null);
    }
  };

  const loadingMessage =
    loadingStep === "uploading"
      ? "Uploading and parsing your resume..."
      : "Analyzing resume & generating MNC-level questions...";

  return (
    <div className="min-h-screen bg-background">
      {/* ── Hero ── */}
      <div className="max-w-4xl mx-auto px-4 pt-16 pb-12 space-y-10">
        <header className="text-center space-y-4">
          <div className="inline-flex items-center gap-2 bg-primary/10 border border-primary/20 rounded-full px-4 py-1.5 text-primary text-sm font-medium mb-2">
            <Sparkles className="h-3.5 w-3.5" />
            Powered by GPT-4 · MNC-Grade Questions
          </div>
          <h1 className="text-4xl md:text-5xl font-bold gradient-text leading-tight">
            AI Interview Generator
          </h1>
          <p className="text-muted-foreground max-w-xl mx-auto text-lg">
            Upload your resume and receive deeply personalized interview questions
            tailored to Google, Amazon &amp; Microsoft interview standards.
          </p>

          {/* Feature badges */}
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            {[
              { icon: Zap, label: "Context-aware questions" },
              { icon: Shield, label: "No generic filler" },
              { icon: Award, label: "Top MNC calibrated" },
            ].map(({ icon: Icon, label }) => (
              <span
                key={label}
                className="flex items-center gap-1.5 text-xs text-muted-foreground bg-secondary/60 border border-border/50 rounded-full px-3 py-1"
              >
                <Icon className="h-3 w-3 text-primary" />
                {label}
              </span>
            ))}
          </div>
        </header>

        {/* ── Upload Card ── */}
        <ResumeUpload onUpload={handleUpload} isLoading={isLoading} />

        {/* ── Loading State ── */}
        {isLoading && (
          <div className="text-center py-14 space-y-5">
            <div className="relative mx-auto w-16 h-16">
              <div className="absolute inset-0 rounded-full border-4 border-primary/20" />
              <div className="absolute inset-0 rounded-full border-4 border-transparent border-t-primary animate-spin" />
              <Sparkles className="absolute inset-0 m-auto h-6 w-6 text-primary" />
            </div>
            <div className="space-y-1">
              <p className="text-foreground font-medium">{loadingMessage}</p>
              <p className="text-sm text-muted-foreground">
                This usually takes 15–30 seconds for thorough analysis.
              </p>
            </div>
          </div>
        )}

        {/* ── Results ── */}
        {questions && <QuestionsDisplay data={questions} />}
      </div>
    </div>
  );
};

export default Index;
