import Image from "next/image";
import type { BallotDuel } from "../model/war";
import { DRAWING_SIZES } from "./BallotDrawing";

/** Loads the next duel's drawings ahead, behind the ones on screen. */
export function DuelPreload({ duel }: { duel: BallotDuel }) {
  return (
    <div aria-hidden="true" className="hidden">
      {[duel.left, duel.right].map(({ image_url }) => (
        <Image
          key={image_url}
          src={image_url}
          alt=""
          width={1}
          height={1}
          sizes={DRAWING_SIZES}
          loading="eager"
          fetchPriority="low"
        />
      ))}
    </div>
  );
}
