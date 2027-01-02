"use client";

import type { RefObject } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "@/components/ui/toast";
import { ReportDialog } from "../components/ReportDialog";
import { ReportSimpleForm } from "../components/ReportSimpleForm";
import { simpleReportFailure, type SimpleReportValues } from "../model/report-simple";

export interface ReportDialogState {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The control that opened the dialog; focus goes back to it. */
  returnFocusRef: RefObject<HTMLElement | null>;
}

interface ReportSimpleDialogContainerProps<Reason extends string> extends ReportDialogState {
  /** What is reported, as in "Report clan". */
  subject: string;
  description: string;
  reasons: [Reason, string][];
  send: (values: SimpleReportValues<Reason>) => Promise<void>;
}

export function ReportSimpleDialogContainer<Reason extends string>({
  subject,
  description,
  reasons,
  send,
  open,
  onOpenChange,
  returnFocusRef,
}: ReportSimpleDialogContainerProps<Reason>) {
  const report = useMutation({ mutationFn: send });

  const submit = async (values: SimpleReportValues<Reason>): Promise<string | null> => {
    try {
      await report.mutateAsync(values);
    } catch (error) {
      return simpleReportFailure(error, subject);
    }
    // Close first: while a modal is open, screen readers can't reach a toast behind it.
    onOpenChange(false);
    toast.add({ type: "success", title: "Thanks — our team will review it." });
    return null;
  };

  return (
    <ReportDialog
      title={`Report ${subject}`}
      description={description}
      open={open}
      // Stays open while sending: a failure has to be seen, and it is shown in the form.
      onOpenChange={(next) => (next || !report.isPending) && onOpenChange(next)}
      returnFocusRef={returnFocusRef}
    >
      <ReportSimpleForm reasons={reasons} onSubmit={submit} />
    </ReportDialog>
  );
}
