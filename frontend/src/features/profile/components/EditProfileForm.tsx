"use client";

import { useId, useState } from "react";
import Image from "next/image";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Camera, Loader2, Sparkles } from "lucide-react";
import { DialogClose, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { AvatarPicker, FieldError } from "@/features/auth";
import {
  BIO_MAX_LENGTH,
  DISPLAY_NAME_MAX_LENGTH,
  editProfileSchema,
  type EditProfileValues,
} from "../model/edit-profile-schema";
import type { ProfileSaveError } from "../model/profile-errors";
import { BannerPicker } from "./BannerPicker";

export interface EditProfileFormProps {
  defaults: EditProfileValues;
  username: string;
  /** Resolves to null on success, or to the field that should show the server's error. */
  onSave: (values: EditProfileValues) => Promise<ProfileSaveError | null>;
  onSaved: () => void;
}

/**
 * Mounted only while the dialog is open, so each open starts from `defaults` and a background
 * refetch of the profile never overwrites what the user is typing.
 */
export function EditProfileForm({ defaults, username, onSave, onSaved }: EditProfileFormProps) {
  const ids = { name: useId(), bio: useId(), avatar: useId(), banner: useId() };
  const [showAvatarPicker, setShowAvatarPicker] = useState(false);
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<EditProfileValues>({
    resolver: zodResolver(editProfileSchema),
    mode: "onTouched",
    defaultValues: defaults,
  });
  const [avatar, bio, displayName] = useWatch({ control, name: ["avatarUrl", "bio", "displayName"] });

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
                invalid={Boolean(errors.bannerUrl)}
                describedBy={errors.bannerUrl ? ids.banner : undefined}
              />
            )}
          />
          {errors.bannerUrl?.message && <FieldError id={ids.banner} message={errors.bannerUrl.message} />}
        </div>

        <div className="flex items-center gap-4">
          <div className="relative w-20 h-20 rounded-full overflow-hidden border-2 border-border/80 bg-secondary shrink-0 flex items-center justify-center">
            {avatar ? (
              <Image src={avatar} alt="" fill sizes="80px" className="object-cover" />
            ) : (
              <span aria-hidden="true" className="font-heading font-black text-lg text-muted-foreground">
                {username.slice(0, 2).toUpperCase()}
              </span>
            )}
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs font-bold text-foreground">Avatar</span>
            <span className="text-[11px] text-muted-foreground">Choose from the built-in SenkaiHub avatars.</span>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              aria-expanded={showAvatarPicker}
              onClick={() => setShowAvatarPicker((prev) => !prev)}
              className="h-7 text-xs w-fit px-3 mt-1 cursor-pointer gap-1.5"
            >
              <Camera aria-hidden="true" className="size-3.5" />
              {showAvatarPicker ? "Hide Avatars" : "Choose Avatar"}
            </Button>
          </div>
        </div>
        {showAvatarPicker && (
          <Controller
            control={control}
            name="avatarUrl"
            render={({ field }) => (
              <AvatarPicker
                value={field.value}
                username={displayName || username}
                showPreview={false}
                onChange={field.onChange}
              />
            )}
          />
        )}
        {errors.avatarUrl?.message && <FieldError id={ids.avatar} message={errors.avatarUrl.message} />}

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
          disabled={isSubmitting}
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
