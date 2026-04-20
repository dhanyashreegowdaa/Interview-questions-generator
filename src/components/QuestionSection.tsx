import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

interface QuestionSectionProps {
  title: string;
  questions: string[];
  color: string;
}

const QuestionSection = ({ title, questions, color }: QuestionSectionProps) => {
  const [open, setOpen] = useState(true);

  if (!questions.length) return null;

  return (
    <div className="space-y-2">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 w-full text-left"
      >
        {open ? <ChevronDown className="h-4 w-4 text-muted-foreground" /> : <ChevronRight className="h-4 w-4 text-muted-foreground" />}
        <span className={`text-sm font-semibold uppercase tracking-wider ${color}`}>{title}</span>
        <span className="text-xs text-muted-foreground">({questions.length})</span>
      </button>
      {open && (
        <ul className="space-y-2 pl-6">
          {questions.map((q, i) => (
            <li key={i} className="text-sm text-secondary-foreground leading-relaxed flex gap-3">
              <span className="text-muted-foreground font-mono text-xs mt-0.5">{i + 1}.</span>
              {q}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default QuestionSection;
