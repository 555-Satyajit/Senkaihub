"use client";

import type { ReactNode } from "react";
import { MOTTO_MAX, NAME_MAX, TAG_MAX } from "../model/create-clan-form";
import { ClanTextField } from "./ClanTextField";

interface ClanIdentityFieldsProps {
  /** The crest and banner pickers. */
  images: ReactNode;
  focusField: ReactNode;
  /** A clan keeps its tag for good, so editing leaves it out. */
  withTag?: boolean;
}

export function ClanIdentityFields({ images, focusField, withTag = true }: ClanIdentityFieldsProps) {
  return (
    <>
      <ClanTextField name="name" label="Name" maxLength={NAME_MAX} required />
      {withTag && (
        <ClanTextField
          name="tag"
          label="Tag"
          maxLength={TAG_MAX}
          hint="2-5 letters or numbers. It can't be changed later."
          required
          isCode
        />
      )}
      <ClanTextField
        name="motto"
        label="Motto"
        maxLength={MOTTO_MAX}
        placeholder="One line people will see in the directory"
      />
      {focusField}
      {images}
    </>
  );
}
