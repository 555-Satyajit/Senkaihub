"use client";

import { useState } from "react";
import Image from "next/image";
import { Camera } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AvatarPicker, FieldError } from "@/features/auth";

interface AvatarFieldProps {
  value: string;
  onChange: (url: string) => void;
  username: string;
  errorId: string;
  errorMessage?: string;
}

/** Current avatar preview with a toggle that reveals the built-in avatar picker. */
export function AvatarField({ value, onChange, username, errorId, errorMessage }: AvatarFieldProps) {
  const [showPicker, setShowPicker] = useState(false);

  return (
    <>
      <div className="flex items-center gap-4">
        <div className="relative w-20 h-20 rounded-full overflow-hidden border-2 border-border/80 bg-secondary shrink-0 flex items-center justify-center">
          {value ? (
            <Image src={value} alt="" fill sizes="80px" className="object-cover" />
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
            aria-expanded={showPicker}
            onClick={() => setShowPicker((prev) => !prev)}
            className="h-7 text-xs w-fit px-3 mt-1 cursor-pointer gap-1.5"
          >
            <Camera aria-hidden="true" className="size-3.5" />
            {showPicker ? "Hide Avatars" : "Choose Avatar"}
          </Button>
        </div>
      </div>
      {showPicker && (
        <AvatarPicker value={value} username={username} showPreview={false} onChange={onChange} />
      )}
      {errorMessage && <FieldError id={errorId} message={errorMessage} />}
    </>
  );
}
