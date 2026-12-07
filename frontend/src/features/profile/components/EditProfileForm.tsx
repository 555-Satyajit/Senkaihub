"use client";

import { useEffect, useId } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Sparkles } from "lucide-react";
import { DialogClose, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { FieldError } from "@/features/auth";
import { isUploadBusy, type BannerUploadState } from "@/features/media";
import {
  BIO_MAX_LENGTH,
  DISPLAY_NAME_MAX_LENGTH,
  editProfileSchema,
  type EditProfileValues,
} from "../model/edit-profile-schema";
import { isPresetBanner } from "../model/banners";
import type { ProfileSaveError } from "../model/profile-errors";
import { AvatarField } from "./AvatarField";
import { BannerPicker } from "./BannerPicker";

export interface EditProfileFormProps {
  defaults: EditProfileValues;
  username: string;
  /** Resolves to null on success, or to the field that should show the server's error. */
  onSave: (values: EditProfileValues) => Promise<ProfileSaveError | null>;
  onSaved: () => void;
  bannerUpload: { state: BannerUploadState; onUpload: (file: File) => void };
}

/**
 * Mounted only while the dialog is open, so each open starts from `defaults` and a background
 * refetch of the profile never overwrites what the user is typing.
 */
export function EditProfileForm({
  defaults,
  username,
  onSave,
  onSaved,
  bannerUpload,
}: EditProfileFormProps) {
  const ids = { name: useId(), bio: useId(), avatar: useId(), banner: useId() };
  const {
    register,
    control,
    handleSubmit,
    setError,
    setValue,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm<EditProfileValues>({
    resolver: zodResolver(editProfileSchema),
    mode: "onTouched",
    defaultValues: defaults,
  });
  const [bio, displayName] = useWatch({ control, name: ["bio", "displayName"] });

  const upload = bannerUpload.state;
  const newBannerUrl = upload.phase === "ready" ? upload.bannerUrl : null;
  // A processed upload, or the uploaded banner the profile already uses, stays selectable.
  const uploadedUrl = newBannerUrl ?? (isPresetBanner(defaults.bannerUrl) ? null : defaults.bannerUrl);
  useEffect(() => {
    if (newBannerUrl) setValue("bannerUrl", newBannerUrl, { shouldDirty: true });
  }, [newBannerUrl, setValue]);

  // Starting another upload makes the server discard the unsaved one, and the picker stops
  // offering it, so stop selecting it too, whether or not the new attempt succeeds.
  const uploadFile = (file: File) => {
    if (newBannerUrl && getValues("bannerUrl") === newBannerUrl) {
      setValue("bannerUrl", defaults.bannerUrl, { shouldDirty: true });
    }
    bannerUpload.onUpload(file);
  };

  const submit = handleSubmit(async (values) => {
    const failure = await onSave(values);
    if (!failure) return onSaved();
    if (failure.field === "root") setError("root.server", { message: failure.message });
    else setError(failure.field, { message: failure.message }, { shouldFocus: true });
  });

  return (
    <form onSubmit={submit} noValidate className="flex flex-col">
      <DialogHeader className="px-6 py-4 border-b border-border/50 bg-secondary/30">
        <DialogTitle className="font-heading font-black text-base sm:text-lg text-foreground flex items-center gap-2">
          <Sparkles aria-hidden="true" className="w-4 h-4 text-accent" />
          Edit Hunter Profile
        </DialogTitle>
      </DialogHeader>

      <div className="p-6 flex flex-col gap-5 max-h-[70vh] overflow-y-auto">
        {errors.root?.server && (
          <p role="alert" className="p-3 rounded-lg bg-destructive/15 border border-destructive/40 text-foreground text-xs font-medium">
            {errors.root.server.message}
          </p>
        )}

        <div className="flex flex-col gap-2">
          <Controller
            control={control}
            name="bannerUrl"
            render={({ field }) => (
              <BannerPicker
                value={field.value}
                onChange={field.onChange}
                uploadedUrl={uploadedUrl}
                upload={upload}
                onUploadFile={uploadFile}
                invalid={Boolean(errors.bannerUrl)}
                describedBy={errors.bannerUrl ? ids.banner : undefined}
              />
            )}
          />
          {errors.bannerUrl?.message && <FieldError id={ids.banner} message={errors.bannerUrl.message} />}
        </div>

        <Controller
          control={control}
          name="avatarUrl"
          render={({ field }) => (
            <AvatarField
              value={field.value}
              onChange={field.onChange}
              username={displayName || username}
              errorId={ids.avatar}
              errorMessage={errors.avatarUrl?.message}
            />
          )}
        />

        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor={ids.name} className="text-xs font-bold text-foreground">
              Display Name
            </Label>
            <span className="text-[10px] text-muted-foreground">
              {displayName.length}/{DISPLAY_NAME_MAX_LENGTH}
            </span>
          </div>
          <Input
            id={ids.name}
            {...register("displayName")}
            maxLength={DISPLAY_NAME_MAX_LENGTH}
            placeholder={username}
            aria-invalid={Boolean(errors.displayName)}
            aria-describedby={errors.displayName ? `${ids.name}-error` : undefined}
            className="bg-secondary/40 border-border/70 text-foreground text-xs sm:text-sm h-9"
          />
          {errors.displayName?.message && (
            <FieldError id={`${ids.name}-error`} message={errors.displayName.message} />
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor={ids.bio} className="text-xs font-bold text-foreground">
              Bio / Hunter Lore
            </Label>
            <span className="text-[10px] text-muted-foreground">
              {bio.length}/{BIO_MAX_LENGTH}
            </span>
          </div>
          <Textarea
            id={ids.bio}
            {...register("bio")}
            maxLength={BIO_MAX_LENGTH}
            rows={3}
            placeholder="Tell your clan about your anime tastes and war record..."
            aria-invalid={Boolean(errors.bio)}
            aria-describedby={errors.bio ? `${ids.bio}-error` : undefined}
            className="bg-secondary/40 border-border/70 text-foreground text-xs sm:text-sm resize-none leading-relaxed"
          />
          {errors.bio?.message && <FieldError id={`${ids.bio}-error`} message={errors.bio.message} />}
        </div>
      </div>

      <DialogFooter className="px-6 py-5 border-t border-border/50 bg-secondary/20 flex items-center justify-end gap-2">
        <DialogClose
          render={
            <Button type="button" variant="ghost" size="sm" className="h-8 text-xs font-medium cursor-pointer">
              Cancel
            </Button>
          }
        />
        <Button
          type="submit"
          size="sm"
          disabled={isSubmitting || isUploadBusy(upload)}
          className="h-8 px-5 rounded-lg text-xs font-semibold text-primary-foreground border-0 bg-(image:--gradient-btn) hover:brightness-110 active:scale-95 transition-all cursor-pointer"
        >
          {isSubmitting ? (
            <>
              <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
              Saving…
            </>
          ) : (
            "Save Changes"
          )}
        </Button>
      </DialogFooter>
    </form>
  );
}
