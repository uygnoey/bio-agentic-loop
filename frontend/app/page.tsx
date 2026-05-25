import { LoopConsole } from "@/components/loop-console";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

/**
 * Root route. Renders the interpretation-boundary banner (kept visible at all
 * times) followed by the live loop console: objective form + picker, the
 * 6-stage rail, Evidence Ledger, ranking board, validation/analysis panel, and
 * the "Run next round" closed-loop control. All data is loaded from the backend
 * via lib/api.ts inside <LoopConsole>.
 */
export default function HomePage() {
  return (
    <main id="main-content" className="container mx-auto max-w-6xl px-6 py-12">
      <header className="mb-8 space-y-3">
        <Badge variant="outline">MVP</Badge>
        <h1 className="text-3xl font-semibold tracking-tight">
          Bio ML Agentic Loop
        </h1>
        <p className="max-w-3xl text-muted-foreground">
          Run and observe a closed 6-stage agentic loop for biology research:
          Objective &rarr; Evidence &rarr; Hypothesis &rarr; Critic/Rank &rarr;
          Validation Plan &rarr; Analysis/Update.
        </p>
      </header>

      <Card className="mb-10">
        <CardHeader>
          <CardTitle className="text-lg">Interpretation boundary</CardTitle>
          <CardDescription>Read this before using the app.</CardDescription>
        </CardHeader>
        <CardContent className="text-sm leading-relaxed text-muted-foreground">
          The agent is a <strong>candidate-hypothesis engine</strong>. Its
          outputs are <strong>falsifiable candidates, not biological
          evidence</strong>. Every hypothesis carries a falsifier describing how
          it would be judged wrong. The MVP draws structure only from
          AI&nbsp;Co-Scientist and Robin; it asserts no disease, drug, or
          pathway conclusions.
        </CardContent>
      </Card>

      <LoopConsole />
    </main>
  );
}
