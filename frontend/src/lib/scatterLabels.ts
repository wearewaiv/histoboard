/** Place callouts in a dedicated name column, preserving vertical point order.
 * The caller grows the chart when necessary, so every label gets its own row.
 */
export function placeScatterLabels<T extends { modelId: string; targetY: number }>(
  points: T[], minY: number, maxY: number, gap = 20,
): (T & { labelY: number })[] {
  const sorted = [...points].sort((a, b) => a.targetY - b.targetY || a.modelId.localeCompare(b.modelId));
  if ((sorted.length - 1) * gap > maxY - minY) throw new Error("Insufficient space for model labels");
  const labels = sorted.map(point => ({ ...point, labelY: Math.max(minY, Math.min(maxY, point.targetY)) }));
  for (let i = 1; i < labels.length; i++) labels[i].labelY = Math.max(labels[i].labelY, labels[i - 1].labelY + gap);
  if (labels.length) labels[labels.length - 1].labelY = Math.min(maxY, labels[labels.length - 1].labelY);
  for (let i = labels.length - 2; i >= 0; i--) labels[i].labelY = Math.min(labels[i].labelY, labels[i + 1].labelY - gap);
  return labels;
}
