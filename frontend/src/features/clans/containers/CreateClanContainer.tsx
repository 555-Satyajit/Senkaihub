"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { FormProvider, useForm } from "react-hook-form";
import { CreateClanForm } from "../components/CreateClanForm";
import { useClanImages } from "../hooks/use-clan-images";
import { useCreateClan } from "../hooks/use-create-clan";
import {
  clanFormFailure,
  clanFormSchema,
  CREATE_STEPS,
  EMPTY_CLAN_FORM,
  stepOfField,
  toCreatePayload,
  type ClanFormFailure,
  type ClanFormValues,
} from "../model/create-clan-form";
import { ClanImagesContainer } from "./ClanImagesContainer";

/**
 * The three steps of founding a clan. Mounted only while its dialog is open, so every open starts
 * clean and closing it cancels a running upload.
 */
export function CreateClanContainer({ onCreated }: { onCreated: () => void }) {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [failure, setFailure] = useState<ClanFormFailure | null>(null);
  const images = useClanImages();
  const create = useCreateClan();
  const form = useForm<ClanFormValues>({
    resolver: zodResolver(clanFormSchema),
    mode: "onTouched",
    defaultValues: EMPTY_CLAN_FORM,
  });
  const { setFocus } = form;

  // A refused field may be on a step that has only just been drawn again.
  useEffect(() => {
    if (failure && !failure.field.startsWith("root.")) {
      setFocus(failure.field as Parameters<typeof setFocus>[0]);
    }
  }, [failure, setFocus]);

  const show = (next: ClanFormFailure) => {
    setStep(stepOfField(next.field) ?? step);
    form.setError(next.field, { message: next.message });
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

  const next = async () => {
    if (step === CREATE_STEPS.length - 1) return submit();
    if (await form.trigger(CREATE_STEPS[step].fields, { shouldFocus: true })) setStep(step + 1);
  };

  return (
    <FormProvider {...form}>
      <CreateClanForm
        step={step}
        images={<ClanImagesContainer images={images} />}
        error={form.formState.errors.root?.server?.message}
        isUploading={images.isBusy}
        isCreating={create.isPending}
        onBack={() => setStep(step - 1)}
        onSubmit={() => void next()}
      />
    </FormProvider>
  );
}
