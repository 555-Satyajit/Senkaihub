"use client";

import { useState, useRef, useEffect } from "react";
import Image from "next/image";
import { Camera, Sparkles } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AvatarPicker } from "@/features/auth/components/AvatarPicker";
import { UserProfile } from "../model/profile-types";
import { CLAN_DESTINATIONS } from "@/features/create-post/model/create-post-types";

interface EditProfileDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  profile: UserProfile;
  onSave: (updated: Partial<UserProfile>) => boolean;
}

export function EditProfileDialog({
  open,
  onOpenChange,
  profile,
  onSave,
}: EditProfileDialogProps) {
  const avatarInputRef = useRef<HTMLInputElement>(null);
  const bannerInputRef = useRef<HTMLInputElement>(null);

  const [name, setName] = useState(profile.name);
  const [bio, setBio] = useState(profile.bio);
  const [clanName, setClanName] = useState(profile.clanName);
  const [avatar, setAvatar] = useState(profile.avatar);
  const [bannerImage, setBannerImage] = useState(profile.bannerImage);
  const [showAvatarPicker, setShowAvatarPicker] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setName(profile.name);
      setBio(profile.bio);
      setClanName(profile.clanName);
      setAvatar(profile.avatar);
      setBannerImage(profile.bannerImage);
      setErrorMessage(null);
    }
  }, [open, profile]);

  // Sync state whenever dialog opens with latest profile
  const handleOpenChange = (newOpen: boolean) => {
    if (newOpen) {
      setName(profile.name);
      setBio(profile.bio);
      setClanName(profile.clanName);
      setAvatar(profile.avatar);
      setBannerImage(profile.bannerImage);
      setErrorMessage(null);
    }
    onOpenChange(newOpen);
  };

  const handleAvatarFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      const file = e.target.files[0];
      const reader = new FileReader();
      reader.onload = (ev) => {
        if (typeof ev.target?.result === "string") {
          setAvatar(ev.target.result);
        }
      };
      reader.readAsDataURL(file);
    }
  };

  const handleBannerFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      const file = e.target.files[0];
      const reader = new FileReader();
      reader.onload = (ev) => {
        if (typeof ev.target?.result === "string") {
          setBannerImage(ev.target.result);
        }
      };
      reader.readAsDataURL(file);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const success = onSave({
      name: name.trim() || profile.name,
      bio: bio.trim(),
      clanName,
      avatar,
      bannerImage,
    });
    if (success) {
      onOpenChange(false);
    } else {
      setErrorMessage("Failed to save changes. Your avatar or banner image may exceed local storage quota. Please try smaller files.");
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-[560px] p-0 bg-card border-border/80 shadow-2xl rounded-2xl overflow-hidden focus:outline-none">
        <form onSubmit={handleSubmit} className="flex flex-col">
          <DialogHeader className="px-6 py-4 border-b border-border/50 bg-secondary/30">
            <DialogTitle className="font-heading font-black text-base sm:text-lg text-foreground flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-accent" />
              Edit Hunter Profile
            </DialogTitle>
          </DialogHeader>

          <div className="p-6 flex flex-col gap-5 max-h-[70vh] overflow-y-auto">
            {/* Error banner if save fails */}
            {errorMessage && (
              <div className="p-3 rounded-xl bg-destructive/15 border border-destructive/40 text-destructive text-xs font-medium">
                {errorMessage}
              </div>
            )}

            {/* Banner Cover Edit */}
            <div className="flex flex-col gap-2">
              <Label className="text-xs font-bold text-muted-foreground uppercase tracking-wider">
                Banner Cover
              </Label>
              <div className="relative w-full h-32 rounded-xl overflow-hidden bg-secondary border border-border/60 group">
                <Image
                  src={bannerImage}
                  alt="Banner preview"
                  fill
                  className="object-cover"
                />
                <button
                  type="button"
                  onClick={() => bannerInputRef.current?.click()}
                  className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-2 text-white text-xs font-semibold cursor-pointer"
                >
                  <Camera className="w-4 h-4" /> Change Banner
                </button>
              </div>
            </div>

            {/* Avatar Edit */}
            <div className="flex items-center gap-4">
              <div className="relative w-20 h-20 rounded-full overflow-hidden border-2 border-border/80 bg-secondary group shrink-0 flex items-center justify-center">
                {avatar ? (
                  <Image
                    src={avatar}
                    alt={name || "User avatar"}
                    fill
                    className="object-cover"
                  />
                ) : (
                  <span className="font-heading font-black text-lg text-muted-foreground">
                    {(name || "SH").slice(0, 2).toUpperCase()}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => setShowAvatarPicker((prev) => !prev)}
                  aria-label="Choose built-in avatar"
                  className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-white cursor-pointer"
                >
                  <Camera className="w-5 h-5" />
                </button>
              </div>

              <div className="flex flex-col gap-1">
                <span className="text-xs font-bold text-foreground">Avatar</span>
                <span className="text-[11px] text-muted-foreground">
                  Choose from 380 built-in SenkaiHub avatars.
                </span>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowAvatarPicker((prev) => !prev)}
                  className="h-7 text-xs w-fit px-3 mt-1 cursor-pointer"
                >
                  {showAvatarPicker ? "Hide Avatars" : "Choose Avatar"}
                </Button>
              </div>
            </div>

            {showAvatarPicker && (
              <div className="pt-1">
                <AvatarPicker
                  value={avatar}
                  username={name || profile.handle}
                  showPreview={false}
                  onChange={(url) => {
                    setAvatar(url);
                    setShowAvatarPicker(false);
                  }}
                />
              </div>
            )}

            {/* Display Name Input */}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="profile-name" className="text-xs font-bold text-foreground">
                Display Name
              </Label>
              <Input
                id="profile-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={40}
                placeholder="Hunter name..."
                className="bg-secondary/40 border-border/70 text-foreground text-xs sm:text-sm h-9"
              />
            </div>

            {/* Bio Input */}
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="profile-bio" className="text-xs font-bold text-foreground">
                  Bio / Hunter Lore
                </Label>
                <span className="text-[10px] text-muted-foreground">
                  {bio.length}/180
                </span>
              </div>
              <Textarea
                id="profile-bio"
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                maxLength={180}
                rows={3}
                placeholder="Tell your clan about your anime tastes and war record..."
                className="bg-secondary/40 border-border/70 text-foreground text-xs sm:text-sm resize-none leading-relaxed"
              />
            </div>
          </div>

          <DialogFooter className="px-6 py-5 border-t border-border/50 bg-secondary/20 flex items-center justify-end gap-2">
            <DialogClose render={
              <Button type="button" variant="ghost" size="sm" className="h-8 text-xs font-medium cursor-pointer">
                Cancel
              </Button>
            } />
            <Button
              type="submit"
              size="sm"
              className="h-8 px-5 rounded-lg text-xs font-semibold text-primary-foreground border-0 hover:brightness-110 active:scale-95 transition-all cursor-pointer"
              style={{ background: "var(--gradient-btn)" }}
            >
              Save Changes
            </Button>
          </DialogFooter>

          {/* Hidden file pickers */}
          <input
            ref={avatarInputRef}
            type="file"
            accept="image/*"
            onChange={handleAvatarFile}
            className="hidden"
          />
          <input
            ref={bannerInputRef}
            type="file"
            accept="image/*"
            onChange={handleBannerFile}
            className="hidden"
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
