"use client";

import { useState } from "react";
import { useProofUploads } from "@/features/media";
import { ProofForm } from "../components/ProofForm";
import { MAX_PROOF_IMAGES, proofImagesProblem, toProofPayload, type ProofPayload } from "../model/proof";

interface ProofFormContainerProps {
  wasRejected: boolean;
  isSending: boolean;
  /** Resolves to null once the proof is sent, or to the message to show. */
  onSend: (payload: ProofPayload) => Promise<string | null>;
}

export function ProofFormContainer({ wasRejected, isSending, onSend }: ProofFormContainerProps) {
  const { images, add, remove, retry } = useProofUploads(MAX_PROOF_IMAGES);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    const states = images.map((image) => image.state);
    const problem = proofImagesProblem(states);
    setError(problem);
    if (!problem) setError(await onSend(toProofPayload(states, note)));
  };

  return (
    <ProofForm
      images={images}
      onAddImages={(files) => setError(add(files))}
      onRemoveImage={(key) => {
        remove(key);
        setError(null);
      }}
      onRetryImage={(key) => {
        retry(key);
        setError(null);
      }}
      note={note}
      onNoteChange={setNote}
      wasRejected={wasRejected}
      error={error}
      isSending={isSending}
      onSubmit={() => void submit()}
    />
  );
}
