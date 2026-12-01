/** Published evaluations with distinct protocols, subsets or checkpoint variants.
 * These never enter the cross-benchmark rankings or scaling calculations.
 */
export interface ReportedEvaluation {
  id: string;
  benchmarkId: string;
  title: string;
  sourceUrl: string;
  additionalSources?: string[];
  retrievedAt: string;
  protocol: string;
  notes: string;
  columns: { id: string; label: string; metric: string }[];
  rows: {
    modelId: string;
    variant?: string;
    values: Record<string, number>;
    /** A reported spread; never silently relabeled as a confidence interval. */
    uncertainty?: Record<string, number>;
    uncertaintyLabel?: string;
  }[];
}
