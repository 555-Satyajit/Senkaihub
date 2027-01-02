"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { FormProvider, useForm } from "react-hook-form";
import { ClanFocusField } from "../components/ClanFocusField";
import { ClanHeaderImagePicker } from "../components/ClanHeaderImagePicker";
import { CreateClanForm } from "../components/CreateClanForm";
import { useClanFocuses } from "../hooks/use-clan-focuses";
import { useClanImages } from "../hooks/use-clan-images";
import { useCreateClan } from "../hooks/use-create-clan";
import {
  clanFormFailure,
  clanFormSchema,
  EMPTY_CLAN_FORM,
  toCreatePayload,
  type ClanFormFailure,
  type ClanFormValues,
} from "../model/create-clan-form";

interface CreateClanContainerProps {
  onCreated: () => void;
  onCancel?: () => void;
}

/**
 * Single-screen clan creation form. Mounted only while its dialog is open, so every open starts
 * clean and closing it cancels a running upload.
 */
export function CreateClanContainer({ onCreated, onCancel }: CreateClanContainerProps) {
  const router = useRouter();
  const [failure, setFailure] = useState<ClanFormFailure | null>(null);
  const images = useClanImages();
  const focuses = useClanFocuses();
  const create = useCreateClan();
  const form = useForm<ClanFormValues>({
    resolver: zodResolver(clanFormSchema),
    mode: "onTouched",
    defaultValues: EMPTY_CLAN_FORM,
  });
  const { setFocus, setError, clearErrors, formState } = form;

  useEffect(() => {
    if (failure && !failure.field.startsWith("root.")) {
      setFocus(failure.field as Parameters<typeof setFocus>[0]);
    }
  }, [failure, setFocus]);

  const show = (next: ClanFormFailure) => {
    setError(next.field, { message: next.message });
    setFailure(next);
  };

  const submit = form.handleSubmit(async (values) => {
    if (images.failed) {
      show({ field: `root.${images.failed}`, message: "Try this image again, or remove it." });
      return;
    }
    try {
      const clan = await create.mutateAsync(toCreatePayload(values, images.uploadIds));
      onCreated();
      router.push(`/clan/${clan.slug}`);
    } catch (error) {
      show(clanFormFailure(error));
    }
  });

  const makeSlot = (kind: "crest" | "banner") => {
    const { state, start, retry, reset } = images.uploads[kind];
    return {
      upload: state,
      error: formState.errors.root?.[kind]?.message,
      onPick: (file: File) => {
        const problem = start(file);
        if (problem) setError(`root.${kind}`, { message: problem });
        else clearErrors(`root.${kind}`);
      },
      onRetry: retry,
      onRemove: () => {
        reset();
        clearErrors(`root.${kind}`);
      },
    };
  };

  return (
    <FormProvider {...form}>
      <CreateClanForm
        images={<ClanHeaderImagePicker crest={makeSlot("crest")} banner={makeSlot("banner")} />}
        focusField={<ClanFocusField list={focuses} />}
        error={formState.errors.root?.server?.message}
        isUploading={images.isBusy}
        isCreating={create.isPending}
        onCancel={onCancel}
        onSubmit={() => void submit()}
      />
    </FormProvider>
  );
}
