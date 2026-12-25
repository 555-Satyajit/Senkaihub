"use client";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";
import { VerifyOcDialog } from "../components/VerifyOcDialog";
import { usePostProof, useSubmitPostProof } from "../hooks/use-post-proof";
import { proofErrorMessage, type ProofPayload } from "../model/proof";
import { ProofFormContainer } from "./ProofFormContainer";

interface VerifyOcDialogContainerProps {
  postId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The control that opened the dialog; focus goes back to it. */
  returnFocusRef: React.RefObject<HTMLElement | null>;
}

export function VerifyOcDialogContainer({
  postId,
  open,
  onOpenChange,
  returnFocusRef,
}: VerifyOcDialogContainerProps) {
  const submitProof = useSubmitPostProof(postId);

  const send = async (payload: ProofPayload): Promise<string | null> => {
    try {
      await submitProof.mutateAsync(payload);
    } catch (error) {
      return proofErrorMessage(error);
    }
    // Close first: while a modal is open, screen readers can't reach a toast behind it.
    onOpenChange(false);
    toast.add({ type: "success", title: "Proof sent. Our team will review it." });
    return null;
  };

  return (
    <VerifyOcDialog
      open={open}
      // Stays open while sending: a failure has to be seen, and it is shown in the form.
      onOpenChange={(next) => (next || !submitProof.isPending) && onOpenChange(next)}
      returnFocusRef={returnFocusRef}
    >
      <ProofState postId={postId} isSending={submitProof.isPending} onSend={send} />
    </VerifyOcDialog>
  );
}

interface ProofStateProps {
  postId: string;
  isSending: boolean;
  onSend: (payload: ProofPayload) => Promise<string | null>;
}

/** Mounted only while the dialog is open, so a feed of cards doesn't ask about every post. */
function ProofState({ postId, isSending, onSend }: ProofStateProps) {
  const { data: proof, isPending, isError, refetch } = usePostProof(postId);

  if (isPending) {
    return (
      <div role="status">
        <span className="sr-only">Loading</span>
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError && proof === undefined) {
    return (
      <div role="alert" className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <p>We couldn’t load this. Check your connection and try again.</p>
        <Button type="button" variant="outline" onClick={() => void refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  if (proof?.status === "pending") {
    return <p className="text-sm">Your proof is being reviewed. The badge appears if it’s approved.</p>;
  }
  if (proof?.status === "approved") {
    // Neutral on purpose: an exclusion can take the badge away, and the author isn't told.
    return (
      <p className="text-sm">
        Your proof for this post was already reviewed, so there’s nothing more to send.
      </p>
    );
  }
  return (
    <ProofFormContainer
      wasRejected={proof?.status === "rejected"}
      isSending={isSending}
      onSend={onSend}
    />
  );
}
