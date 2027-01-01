"use client";

import type { RefObject } from "react";
import { toast } from "@/components/ui/toast";
import { ReportClanForm } from "../components/ReportClanForm";
import { ReportDialog } from "../components/ReportDialog";
import { useReportClan } from "../hooks/use-report-clan";
import { clanReportFailure, type ClanReportValues } from "../model/report-clan";

interface ReportClanDialogContainerProps {
  clanSlug: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The control that opened the dialog; focus goes back to it. */
  returnFocusRef: RefObject<HTMLElement | null>;
}

export function ReportClanDialogContainer({
  clanSlug,
  open,
  onOpenChange,
  returnFocusRef,
}: ReportClanDialogContainerProps) {
  const report = useReportClan(clanSlug);

  const submit = async (values: ClanReportValues): Promise<string | null> => {
    try {
      await report.mutateAsync(values);
    } catch (error) {
      return clanReportFailure(error);
    }
    // Close first: while a modal is open, screen readers can't reach a toast behind it.
    onOpenChange(false);
    toast.add({ type: "success", title: "Thanks — our team will review it." });
    return null;
  };

  return (
    <ReportDialog
      title="Report clan"
      description="Tell us what’s wrong. The clan won’t know who reported it."
      open={open}
      // Stays open while sending: a failure has to be seen, and it is shown in the form.
      onOpenChange={(next) => (next || !report.isPending) && onOpenChange(next)}
      returnFocusRef={returnFocusRef}
    >
      <ReportClanForm onSubmit={submit} />
    </ReportDialog>
  );
}
