"use client";

import type { EvidenceEntry } from "@/lib/api";
import { fmtPercent, orDash } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface EvidenceLedgerProps {
  entries: EvidenceEntry[];
}

/**
 * Evidence Ledger panel. Renders the claim-level evidence table for a round:
 * claim / source / species / assay / confidence / contradiction. Differing
 * species/cell_line/assay are separate rows by design (no prose summaries).
 */
export function EvidenceLedger({ entries }: EvidenceLedgerProps) {
  if (entries.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No evidence entries recorded for this round yet.
      </p>
    );
  }

  return (
    <Table>
      <TableCaption>
        Claim-level evidence ledger — each differing species / cell line / assay
        is a separate entry. Confidence is a corpus signal, not a biological
        conclusion.
      </TableCaption>
      <TableHeader>
        <TableRow>
          <TableHead scope="col">Claim</TableHead>
          <TableHead scope="col">Source</TableHead>
          <TableHead scope="col">Species</TableHead>
          <TableHead scope="col">Assay</TableHead>
          <TableHead scope="col" className="text-right">
            Confidence
          </TableHead>
          <TableHead scope="col">Contradiction</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {entries.map((entry) => (
          <TableRow key={entry.id}>
            <TableCell className="max-w-sm align-top">
              <span className="font-medium">{entry.claim}</span>
              {entry.cell_line || entry.dataset ? (
                <span className="mt-1 block text-xs text-muted-foreground">
                  {[
                    entry.cell_line ? `cell line: ${entry.cell_line}` : null,
                    entry.dataset ? `dataset: ${entry.dataset}` : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              ) : null}
            </TableCell>
            <TableCell className="align-top">
              {entry.provenance_link ? (
                <a
                  href={entry.provenance_link}
                  target="_blank"
                  rel="noreferrer"
                  className="underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {entry.source}
                </a>
              ) : (
                entry.source
              )}
            </TableCell>
            <TableCell className="align-top">{orDash(entry.species)}</TableCell>
            <TableCell className="align-top">{orDash(entry.assay)}</TableCell>
            <TableCell className="text-right align-top tabular-nums">
              {fmtPercent(entry.confidence)}
            </TableCell>
            <TableCell className="max-w-xs align-top">
              {entry.contradiction ? (
                <span className="inline-flex flex-col gap-1">
                  <Badge variant="destructive" className="w-fit">
                    Contradiction
                  </Badge>
                  <span className="text-xs text-muted-foreground">
                    {entry.contradiction}
                  </span>
                </span>
              ) : (
                <span className="text-muted-foreground">{orDash(null)}</span>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
