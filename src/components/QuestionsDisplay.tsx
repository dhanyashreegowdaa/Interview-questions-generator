import { ResumeQuestions } from "@/types/resume";
import QuestionSection from "./QuestionSection";
import { Briefcase, Users } from "lucide-react";

interface QuestionsDisplayProps {
  data: ResumeQuestions;
}

const QuestionsDisplay = ({ data }: QuestionsDisplayProps) => {
  return (
    <div className="space-y-6">
      {data.skills.map((skill, idx) => (
        <div key={idx} className="glass-card p-6 space-y-4">
          <h3 className="text-lg font-bold gradient-text">{skill.name}</h3>
          <QuestionSection title="Basic" questions={skill.questions.basic} color="text-success" />
          <QuestionSection title="Intermediate" questions={skill.questions.intermediate} color="text-primary" />
          <QuestionSection title="Advanced" questions={skill.questions.advanced} color="text-warning" />
          <QuestionSection title="Hardest (MNC-Level)" questions={skill.questions.hardest} color="text-destructive" />
        </div>
      ))}

      {data.project_questions.length > 0 && (
        <div className="glass-card p-6 space-y-4">
          <h3 className="text-lg font-bold flex items-center gap-2">
            <Briefcase className="h-5 w-5 text-primary" />
            <span className="gradient-text">Project Questions</span>
          </h3>
          <ul className="space-y-2">
            {data.project_questions.map((q, i) => (
              <li key={i} className="text-sm text-secondary-foreground leading-relaxed flex gap-3">
                <span className="text-muted-foreground font-mono text-xs mt-0.5">{i + 1}.</span>
                {q}
              </li>
            ))}
          </ul>
        </div>
      )}

      {data.hr_questions.length > 0 && (
        <div className="glass-card p-6 space-y-4">
          <h3 className="text-lg font-bold flex items-center gap-2">
            <Users className="h-5 w-5 text-primary" />
            <span className="gradient-text">HR Questions</span>
          </h3>
          <ul className="space-y-2">
            {data.hr_questions.map((q, i) => (
              <li key={i} className="text-sm text-secondary-foreground leading-relaxed flex gap-3">
                <span className="text-muted-foreground font-mono text-xs mt-0.5">{i + 1}.</span>
                {q}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export default QuestionsDisplay;
