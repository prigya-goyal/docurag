import { Calculator, FileText, Search, TriangleAlert } from "lucide-react";
import type { AgentStep } from "../types";

const TOOLS: Record<string, { label: string; Icon: typeof Search }> = {
  search: { label: "Searched", Icon: Search },
  read_document: { label: "Read document", Icon: FileText },
  calculate: { label: "Calculated", Icon: Calculator },
};

/** Shows which tools the agent used for an answer, in order. */
export default function AgentSteps({ steps }: { steps: AgentStep[] }) {
  return (
    <details className="mb-2 px-1 text-xs text-ink-500 dark:text-ink-300" open>
      <summary className="cursor-pointer">
        Agent took {steps.length} step{steps.length === 1 ? "" : "s"}
      </summary>
      <ol className="mt-1.5 space-y-1.5">
        {steps.map((step, i) => {
          const failed = step.result.startsWith("Error");
          const { label, Icon } = TOOLS[step.tool] ?? { label: "Tried", Icon: TriangleAlert };
          const StepIcon = failed ? TriangleAlert : Icon;
          return (
            <li key={i} className="flex items-start gap-2 min-w-0">
              <StepIcon size={13} className="mt-0.5 shrink-0 text-amber-500" />
              <span className="min-w-0 break-words">
                <span className="font-medium">{label}</span> {step.input}
                {step.tool === "calculate" && !failed ? " = " : " → "}
                {step.result}
              </span>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
