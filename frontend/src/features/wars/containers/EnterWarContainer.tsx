"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "@/components/ui/toast";
import { IMAGE_AGAIN_MESSAGE, needsImageAgain, usePostCategories } from "@/features/create-post";
import { IMAGE_ACCEPT, usePostImageUpload } from "@/features/media";
import { EntryForm, type EntryFormValues } from "../components/EntryForm";
import { EntryImageField } from "../components/EntryImageField";
import { useEnterWar } from "../hooks/use-wars";
import { warErrorMessage } from "../model/war-errors";

function EnterWarForm({ onDone }: { onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const upload = usePostImageUpload();
  const categories = usePostCategories();
  const enter = useEnterWar();
  const [image, setImage] = useState<{ file: File; previewUrl: string } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const previewUrl = image?.previewUrl;
  useEffect(() => {
    if (previewUrl) return () => URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  const choose = (file: File) => {
    const refused = upload.start(file);
    setProblem(refused);
    if (!refused) setImage({ file, previewUrl: URL.createObjectURL(file) });
  };
  const removeImage = () => {
    upload.reset();
    setImage(null);
  };
  const submit = async (values: EntryFormValues) => {
    if (upload.state.phase !== "ready") return;
    setProblem(null);
    try {
      await enter.mutateAsync({ ...values, image_upload_id: upload.state.uploadId });
      toast.add({ type: "success", title: "Your drawing is in. It stays hidden until the results." });
      onDone();
    } catch (error) {
      if (needsImageAgain(error)) removeImage();
      setProblem(needsImageAgain(error) ? IMAGE_AGAIN_MESSAGE : warErrorMessage(error));
    }
  };

  return (
    <EntryForm
      categories={(categories.data ?? [])
        .filter((category) => category.is_war_eligible)
        .map(({ slug, name }) => ({ value: slug, label: name }))}
      categoriesState={categories.data ? "ready" : categories.isError ? "failed" : "loading"}
      onRetryCategories={() => void categories.refetch()}
      hasImage={upload.state.phase === "ready"}
      isSending={enter.isPending}
      problem={problem}
      onSubmit={(values) => void submit(values)}
      onCancel={onDone}
    >
      <input
        ref={input}
        type="file"
        accept={IMAGE_ACCEPT}
        aria-label="Your drawing"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = ""; // so choosing the same file again still fires a change
          if (file) choose(file);
        }}
      />
      <EntryImageField
        image={image}
        upload={upload.state}
        disabled={enter.isPending}
        onChoose={() => input.current?.click()}
        onRemove={removeImage}
        onRetry={upload.retry}
      />
    </EntryForm>
  );
}

/** The button and dialog to send in a drawing. */
export function EnterWarContainer() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <Button type="button" onClick={() => setIsOpen(true)}>
        Submit your drawing
      </Button>
      <Dialog open={isOpen} onOpenChange={setIsOpen}>
        <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Submit your drawing</DialogTitle>
            <DialogDescription>
              It must be your own work, and AI-generated work isn&apos;t allowed. It stays hidden
              until the results are out.
            </DialogDescription>
          </DialogHeader>
          <EnterWarForm onDone={() => setIsOpen(false)} />
        </DialogContent>
      </Dialog>
    </>
  );
}
