"use client";

import { toast } from "@/components/ui/toast";
import { ReportDialog } from "../components/ReportDialog";
import { ReportPostForm } from "../components/ReportPostForm";
import { useReportPost } from "../hooks/use-report-post";
import { reportFailure, type ReportFailure, type ReportValues } from "../model/report-post";

interface ReportPostDialogContainerProps {
  postId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The control that opened the dialog; focus goes back to it. */
  returnFocusRef: React.RefObject<HTMLElement | null>;
}

export function ReportPostDialogContainer({
  postId,
  open,
  onOpenChange,
  returnFocusRef,
}: ReportPostDialogContainerProps) {
  const report = useReportPost(postId);

  const submit = async (values: ReportValues): Promise<ReportFailure | null> => {
    try {
      await report.mutateAsync(values);
    } catch (error) {
      return reportFailure(error);
    }
    // Close first: while a modal is open, screen readers can't reach a toast behind it.
    onOpenChange(false);
    toast.add({ type: "success", title: "Thanks — our team will review it." });
    return null;
  };

  return (
    <ReportDialog
      title="Report post"
      description="Tell us what’s wrong. The author won’t know who reported it."
      open={open}
      // Stays open while sending: a failure has to be seen, and it is shown in the form.
      onOpenChange={(next) => (next || !report.isPending) && onOpenChange(next)}
      returnFocusRef={returnFocusRef}
    >
      <ReportPostForm onSubmit={submit} />
    </ReportDialog>
  );
}
