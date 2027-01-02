"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Check, Pencil, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/toast";
import { useCurrentUser } from "@/features/auth";
import { ApiRequestError } from "@/lib/api/errors";
import { EditProgressDialog } from "../components/EditProgressDialog";
import { SeriesDetailSkeleton } from "../components/SeriesDetailSkeleton";
import { SeriesTile } from "../components/SeriesTile";
import { SeriesUnitsDropdown } from "../components/SeriesUnitsDropdown";
import { useMyProgress, useUpdateJournalProgress } from "../hooks/use-my-progress";
import { useSeriesDetail } from "../hooks/use-series-detail";
import {
  isSeriesCompleted,
  progressSummary,
  seriesStatusLabel,
} from "../model/chronicles";
import {
  highestUnit,
  isAnime,
  kindDisplayName,
  unitName,
  type Series,
} from "../model/series";

interface SeriesDetailContainerProps {
  seriesId: number;
}

/** Full Akashic Record page for one anime, manga, manhwa, or manhua. */
export function SeriesDetailContainer({ seriesId }: SeriesDetailContainerProps) {
  const router = useRouter();
  const { user } = useCurrentUser();
  const detailQuery = useSeriesDetail(seriesId);
  const progressQuery = useMyProgress(Boolean(user));
  const updateProgress = useUpdateJournalProgress();
  const [isEditing, setIsEditing] = useState(false);

  if (detailQuery.isPending) {
    return <SeriesDetailSkeleton />;
  }

  if (detailQuery.isError || !detailQuery.data) {
    const isNotFound =
      detailQuery.error instanceof ApiRequestError && detailQuery.error.status === 404;
    return (
      <div className="mx-auto flex w-full max-w-2xl flex-col items-start gap-3 py-10">
        <h1 className="font-heading text-xl font-black text-foreground">
          {isNotFound ? "Series not found" : "Could not load this record"}
        </h1>
        <p className="text-sm text-muted-foreground">
          {isNotFound
            ? "This title is not in the Akashic Records."
            : "Please try again in a moment."}
        </p>
        <div className="flex gap-2">
          <Button render={<Link href="/chronicles?tab=akashic" />} variant="outline" size="sm">
            Back to Akashic Records
          </Button>
          {!isNotFound && (
            <Button type="button" size="sm" onClick={() => void detailQuery.refetch()}>
              Try again
            </Button>
          )}
        </div>
      </div>
    );
  }

  const series = detailQuery.data;
  const entry = (progressQuery.data ?? []).find((item) => item.series.id === series.id) ?? null;
  const statusText = seriesStatusLabel(series.status, series.kind);
  const completed = entry ? isSeriesCompleted(series, entry.unit) : false;
  const canIncrement = entry ? !completed && entry.unit < highestUnit(series) : false;
  const unitWord = unitName(series.kind);

  const handleSave = (target: Series, unit: number) => {
    updateProgress.mutate(
      { seriesId: target.id, unit },
      {
        onSuccess: () => {
          setIsEditing(false);
          toast.add({ type: "success", title: `Updated ${target.title}.` });
        },
      },
    );
  };

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 pb-8">
      <Link
        href="/chronicles?tab=akashic"
        className="inline-flex w-fit items-center gap-1.5 text-xs font-semibold text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft aria-hidden="true" className="size-4" />
        Back to Akashic Records
      </Link>

      {/* Hero Banner + Poster */}
      <div className="relative overflow-hidden rounded-[16px] border border-border/50 bg-card">
        <div className="relative h-40 w-full bg-secondary/40 sm:h-56">
          {series.banner_url ? (
            <Image
              src={series.banner_url}
              alt={`${series.title} banner`}
              fill
              sizes="(max-width: 1024px) 100vw, 1024px"
              placeholder={series.blur_data_url ? "blur" : "empty"}
              blurDataURL={series.blur_data_url || undefined}
              className="object-cover"
              priority
            />
          ) : (
            <div className="h-full w-full bg-linear-to-r from-primary/25 via-secondary to-accent/20" />
          )}
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-linear-to-t from-background via-background/40 to-transparent"
          />
        </div>

        <div className="relative -mt-16 flex flex-col gap-4 px-4 pb-5 sm:-mt-20 sm:flex-row sm:items-end sm:gap-6 sm:px-6">
          <SeriesTile
            series={series}
            posterOnly={Boolean(series.poster_url)}
            sizes="160px"
            className="h-44 w-32 shrink-0 rounded-[12px] border border-border/60 shadow-lg sm:h-52 sm:w-36"
          />

          <div className="flex min-w-0 flex-1 flex-col gap-2.5">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <span className="rounded-[6px] bg-secondary px-2 py-0.5 text-foreground">
                {kindDisplayName(series.kind)}
              </span>
              {statusText && (
                <span className="rounded-[6px] bg-primary/15 px-2 py-0.5 text-primary">
                  {statusText}
                </span>
              )}
              {series.total_units ? (
                <span className="text-muted-foreground tabular-nums">
                  {series.total_units} {unitWord}
                  {series.total_units === 1 ? "" : "s"}
                </span>
              ) : null}
              {series.start_date && (
                <span className="text-muted-foreground tabular-nums">
                  {series.start_date.slice(0, 4)}
                </span>
              )}
            </div>

            <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
              {series.title}
            </h1>
            {series.title_native && series.title_native !== series.title && (
              <p className="text-xs text-muted-foreground">{series.title_native}</p>
            )}

            {/* Journal Controls */}
            <div className="flex flex-wrap items-center gap-2 pt-1">
              {entry ? (
                <>
                  <span className="inline-flex h-9 items-center gap-1.5 rounded-[8px] bg-secondary px-3 text-xs font-bold text-foreground tabular-nums">
                    <Check aria-hidden="true" className="size-3.5 text-accent" />
                    {progressSummary(series, entry.unit)}
                  </span>
                  {!completed && (
                    <Button
                      type="button"
                      size="sm"
                      disabled={updateProgress.isPending || !canIncrement}
                      onClick={() => handleSave(series, entry.unit + 1)}
                      className="h-9 rounded-[8px] px-3.5 text-xs font-bold tabular-nums"
                    >
                      +1 {isAnime(series.kind) ? "Ep" : "Ch"}
                    </Button>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      updateProgress.reset();
                      setIsEditing(true);
                    }}
                    className="h-9 rounded-[8px] px-3 text-xs font-semibold"
                  >
                    <Pencil aria-hidden="true" className="size-3.5" />
                    Edit
                  </Button>
                </>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => {
                    if (!user) {
                      router.push("/login");
                      return;
                    }
                    updateProgress.reset();
                    setIsEditing(true);
                  }}
                  className="h-9 rounded-[8px] px-4 text-xs font-semibold"
                >
                  <Plus aria-hidden="true" className="size-3.5" />
                  Add to Journal
                </Button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Genres */}
      {series.genres && series.genres.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {series.genres.map((genre) => (
            <span
              key={genre}
              className="rounded-[8px] border border-border/50 bg-secondary/40 px-2.5 py-1 text-xs font-medium text-muted-foreground"
            >
              {genre}
            </span>
          ))}
        </div>
      )}

      {/* Synopsis */}
      {series.synopsis && (
        <section className="space-y-2 border-t border-border/50 pt-5">
          <h2 className="font-heading text-sm font-bold tracking-wider text-muted-foreground uppercase">
            Synopsis
          </h2>
          <p className="max-w-3xl text-sm leading-relaxed whitespace-pre-line text-foreground/90">
            {series.synopsis}
          </p>
        </section>
      )}

      {/* Season Switcher (shown whenever the franchise has multiple linked seasons) */}
      {series.seasons && series.seasons.length > 1 && (
        <section className="space-y-3 border-t border-border/50 pt-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-heading text-sm font-bold tracking-wider text-muted-foreground uppercase">
              Seasons ({series.seasons.length})
            </h2>
          </div>
          <div className="no-scrollbar flex items-stretch gap-2 overflow-x-auto pb-1">
            {series.seasons.map((season, index) => {
              const isCurrent = season.id === series.id;
              const seasonStatus = seriesStatusLabel(season.status, season.kind);
              return (
                <Link
                  key={season.id}
                  href={`/chronicles/${season.id}`}
                  aria-current={isCurrent ? "page" : undefined}
                  className={`flex min-w-[160px] max-w-[220px] shrink-0 flex-col justify-between gap-1 rounded-[10px] border px-3 py-2.5 transition-colors ${
                    isCurrent
                      ? "border-primary bg-primary/15 text-foreground"
                      : "border-border/50 bg-secondary/25 text-muted-foreground hover:border-border hover:bg-secondary/50 hover:text-foreground"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="text-[11px] font-bold tracking-wide uppercase">
                      Season {index + 1}
                    </span>
                    {seasonStatus && season.status !== "finished" && (
                      <span className="rounded-[4px] bg-primary/20 px-1.5 py-0.5 text-[10px] font-bold text-primary">
                        {seasonStatus}
                      </span>
                    )}
                  </div>
                  <p className="line-clamp-1 font-heading text-xs font-bold text-foreground">
                    {season.title}
                  </p>
                  <p className="text-[11px] text-muted-foreground tabular-nums">
                    {season.total_units
                      ? `${season.total_units} ${unitWord}${season.total_units === 1 ? "" : "s"}`
                      : seasonStatus || "TBA"}
                  </p>
                </Link>
              );
            })}
          </div>
        </section>
      )}

      {/* Collapsible Episodes / Chapters List */}
      <SeriesUnitsDropdown
        series={series}
        currentUnit={entry?.unit ?? 0}
        isBusy={updateProgress.isPending}
        onSelectUnit={(unit) => {
          if (!user) {
            router.push("/login");
            return;
          }
          handleSave(series, unit);
        }}
      />

      {/* Official YouTube Trailer */}
      {series.youtube_trailer_id && (
        <section className="space-y-3 border-t border-border/50 pt-5">
          <h2 className="font-heading text-sm font-bold tracking-wider text-muted-foreground uppercase">
            Trailer
          </h2>
          <div className="aspect-video w-full max-w-2xl overflow-hidden rounded-[12px] border border-border/50 bg-secondary/30">
            <iframe
              src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(series.youtube_trailer_id)}`}
              title={`${series.title} official trailer`}
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
              allowFullScreen
              className="h-full w-full"
            />
          </div>
        </section>
      )}

      {/* Related Seasons / Adaptations */}
      {series.relations && series.relations.length > 0 && (
        <section className="space-y-3 border-t border-border/50 pt-5">
          <h2 className="font-heading text-sm font-bold tracking-wider text-muted-foreground uppercase">
            Related Seasons &amp; Works
          </h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
            {series.relations.map((rel) => (
              <Link
                key={`${rel.role}-${rel.series.id}`}
                href={`/chronicles/${rel.series.id}`}
                className="group flex flex-col gap-1.5"
              >
                <SeriesTile
                  series={rel.series}
                  className="aspect-[3/4] w-full rounded-[12px] border border-border/40"
                />
                <span className="text-[11px] font-semibold text-muted-foreground capitalize">
                  {rel.role.replace("_", " ")}
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <EditProgressDialog
        series={isEditing ? series : null}
        initialUnit={entry?.unit ?? 0}
        isSaving={updateProgress.isPending}
        errorMessage={
          updateProgress.isError ? "Could not save progress. Please try again." : null
        }
        onClose={() => setIsEditing(false)}
        onSave={handleSave}
      />
    </div>
  );
}
