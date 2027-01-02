"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { FormProvider, useForm } from "react-hook-form";
import { toast } from "@/components/ui/toast";
import { ClanFocusField } from "../components/ClanFocusField";
import { ClanProfileForm } from "../components/ClanProfileForm";
import { useClanFocuses } from "../hooks/use-clan-focuses";
import { useClanImages } from "../hooks/use-clan-images";
import { useUpdateClan } from "../hooks/use-clan-actions";
import type { ClanDetails } from "../model/clan";
import { clanFormFailure, clanFormSchema, type ClanFormValues } from "../model/create-clan-form";
import { clanFormDefaults, toClanUpdate } from "../model/edit-clan-form";
import { ClanImagesContainer } from "./ClanImagesContainer";

const KEPT = { crest: false, banner: false };

/** Edits the clan. What is typed stays put when the clan is fetched again in the background. */
export function ClanProfileContainer({ clan }: { clan: ClanDetails }) {
  const images = useClanImages();
  const focuses = useClanFocuses();
  const update = useUpdateClan(clan.slug);
  const [initial, setInitial] = useState(() => clanFormDefaults(clan));
  const [removed, setRemoved] = useState(KEPT);
  const form = useForm<ClanFormValues>({
    resolver: zodResolver(clanFormSchema),
    mode: "onTouched",
    defaultValues: initial,
  });

  const save = form.handleSubmit(async (values) => {
    if (images.failed) {
      form.setError(`root.${images.failed}`, { message: "Try this image again, or remove it." });
      return;
    }
    const { crest, banner } = images.uploadIds;
    const payload = toClanUpdate(initial, values, {
      crest: { uploadId: crest, isRemoved: removed.crest },
      banner: { uploadId: banner, isRemoved: removed.banner },
    });
    if (Object.keys(payload).length === 0) {
      toast.add({ type: "info", title: "Nothing changed." });
      return;
    }
    try {
      const saved = clanFormDefaults(await update.mutateAsync(payload));
      setInitial(saved);
      form.reset(saved);
      setRemoved(KEPT);
      images.uploads.crest.reset();
      images.uploads.banner.reset();
      toast.add({ type: "success", title: "Clan saved." });
    } catch (error) {
      const failure = clanFormFailure(error);
      form.setError(failure.field, { message: failure.message }, { shouldFocus: true });
    }
  });

  return (
    <FormProvider {...form}>
      <ClanProfileForm
        images={
          <ClanImagesContainer
            images={images}
            current={{
              crest: removed.crest ? "" : clan.crest_url,
              banner: removed.banner ? "" : clan.banner_url,
            }}
            onRemoveCurrent={(kind) => setRemoved({ ...removed, [kind]: true })}
          />
        }
        focusField={
          <ClanFocusField
            list={focuses}
            current={clan.focus}
            className="rounded-[10px] border-border/50 bg-secondary/40 text-sm hover:bg-secondary/60"
          />
        }
        error={form.formState.errors.root?.server?.message}
        isUploading={images.isBusy}
        isSaving={update.isPending}
        onSubmit={() => void save()}
      />
    </FormProvider>
  );
}
