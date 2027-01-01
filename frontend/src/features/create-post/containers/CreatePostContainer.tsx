"use client";

import { useState, useRef, useEffect } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { 
  X, 
  ChevronDown, 
  Check, 
  ImageIcon, 
  ShieldAlert,
  Sparkles,
  BarChart2
} from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/toast";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Dialog,
  DialogContent,
  DialogTitle,
} from "@/components/ui/dialog";
import { 
  POST_CLASSIFICATIONS, 
  PostClassification,
  POPULAR_TAGS
} from "../model/create-post-types";
import { PostCategory } from "@/features/feed/model/feed-types";
import { newIdempotencyKey } from "@/lib/idempotency";
import {
  createPost,
  fetchPostCategories,
  type ApiPostCategory,
} from "../api/create-post-api";
import { ApexGallerySwitch } from "../components/ApexGallerySwitch";
import { PostTargetPicker } from "../components/PostTargetPicker";
import { VaultTargetFields } from "../components/VaultTargetFields";
import { vaultHref } from "@/features/clans";
import { usePostTarget } from "../hooks/use-post-target";
import { useUnlockUnit } from "../hooks/use-unlock-unit";
import { targetPayload } from "../model/clan-target";
import { PostImageAttachment } from "../components/PostImageAttachment";
import { ProvenancePicker } from "../components/ProvenancePicker";
import { canEnterApexGallery, needsAiCategory } from "../model/apex-gallery";
import {
  IMAGE_AGAIN_MESSAGE,
  canSubmitPost,
  earlierVersionText,
  isEarlierVersion,
  needsImageAgain,
  submissionFor,
  type PostSubmission,
} from "../model/post-submission";
import {
  EMPTY_PROVENANCE,
  provenanceOf,
  provenancePayload,
  sourceUrlProblem,
  type ProvenanceDraft,
} from "../model/provenance";
import { IMAGE_ACCEPT, isPostUploadBusy, usePostImageUpload } from "@/features/media";

function mapClassificationToCategory(classification: PostClassification): PostCategory {
  switch (classification) {
    case "Fan Art & Illustrations":
      return "Fan Art";
    case "Cosplay Showcase":
      return "Cosplay";
    case "Battle Clips / AMV":
      return "Anime Edit";
    case "Clan Raid Strategy":
      return "Clan Raid Strategy";
    case "Manga & Theory":
      return "Manga & Theory";
    default:
      return "Discussion";
  }
}

const MAX_CAPTION_CHARS = 2000;

const SPOILER_SAFE_OPTIONS = [
  "Episode 1",
  "Episode 6",
  "Episode 12 (Season Finale)",
  "Season 2, Episode 5",
  "Manga Chapter 50+",
  "Manga Chapter 100+",
];

interface CreatePostContainerProps {
  /** The clan named in the page's address. It is preselected if it is the visitor's own. */
  requestedClan?: string | null;
  /** The spoiler vault of that clan named in the address. Without it, nothing is posted. */
  requestedVault?: string | null;
}

export function CreatePostContainer({
  requestedClan = null,
  requestedVault = null,
}: CreatePostContainerProps) {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const [title, setTitle] = useState("");
  const [rawText, setRawText] = useState("");
  const destination = usePostTarget(requestedClan, requestedVault);
  const { target, isForVault } = destination;
  const unlockUnit = useUnlockUnit(target);
  const [categories, setCategories] = useState<ApiPostCategory[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<ApiPostCategory | null>(null);
  const [openCategoryCombobox, setOpenCategoryCombobox] = useState(false);

  useEffect(() => {
    fetchPostCategories()
      .then((cats) => {
        setCategories(cats);
      })
      .catch(() => {});
  }, []);
  const [image, setImage] = useState<{ file: File; previewUrl: string } | null>(null);
  const [imageProblem, setImageProblem] = useState<string | null>(null);
  const imageUpload = usePostImageUpload();
  const [hasSpoilerMark, setHasSpoilerMark] = useState(false);
  const isSpoiler = hasSpoilerMark && !isForVault; // a vault hides its posts by itself
  const [spoilerThreshold, setSpoilerThreshold] = useState(SPOILER_SAFE_OPTIONS[2]);
  const [includeInGallery, setIncludeInGallery] = useState(false);
  const [provenanceDraft, setProvenanceDraft] = useState<ProvenanceDraft>(EMPTY_PROVENANCE);
  const [showSourceProblem, setShowSourceProblem] = useState(false);
  const sourceUrlRef = useRef<HTMLInputElement>(null);
  const [showPoll, setShowPoll] = useState(false);
  const [pollOptions, setPollOptions] = useState<string[]>(["", ""]);
  const [pollDuration, setPollDuration] = useState("1 day");
  const [isImagePreviewOpen, setIsImagePreviewOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const pendingSubmission = useRef<PostSubmission | null>(null);

  // The preview is an object URL, which stays in memory until it is revoked.
  const previewUrl = image?.previewUrl ?? "";
  useEffect(() => {
    if (previewUrl) return () => URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  const charCount = rawText.length;
  const isNearLimit = charCount >= MAX_CAPTION_CHARS - 50;
  const isOverLimit = charCount > MAX_CAPTION_CHARS;
  const upload = imageUpload.state;
  const isUploading = isPostUploadBusy(upload);
  const aiMetadataDetected = upload.phase === "ready" && upload.aiMetadataDetected;
  // Only asked about an image, so a text post is always the default.
  const provenance = image ? provenanceOf(provenanceDraft, aiMetadataDetected) : "original";
  const sourceProblem = sourceUrlProblem(provenance, provenanceDraft.sourceUrl);
  const hasUsableImage = image !== null && upload.phase !== "failed";
  const canEnterGallery =
    !isForVault && canEnterApexGallery(selectedCategory, hasUsableImage, provenance);

  const handleSelectCategory = (cat: ApiPostCategory) => {
    setSelectedCategory(cat);
    setOpenCategoryCombobox(false);
    if (!cat.is_gallery_eligible) {
      setIncludeInGallery(false);
    }
  };

  const clearImage = () => {
    imageUpload.reset();
    setImage(null);
    setImageProblem(null);
    setIsImagePreviewOpen(false);
  };

  const handleRemoveImage = () => {
    clearImage();
    setIncludeInGallery(false);
    setProvenanceDraft(EMPTY_PROVENANCE);
    setShowSourceProblem(false);
  };

  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setRawText(e.target.value);
  };

  const handleAddPopularTag = (tag: string) => {
    if (!rawText.includes(tag) && charCount + tag.length + 1 <= MAX_CAPTION_CHARS) {
      setRawText((prev) => (prev ? `${prev.trim()} ${tag}` : tag));
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // so choosing the same file again still fires a change
    if (!file) return;
    setSubmitError(null);
    const problem = imageUpload.start(file);
    setImageProblem(problem);
    if (problem) return; // keep the image that was already there
    setImage({ file, previewUrl: URL.createObjectURL(file) });
  };

  const hasTarget = ["public", "clan", "vault"].includes(target.status);
  const canPost =
    hasTarget &&
    Boolean(selectedCategory) &&
    canSubmitPost({ title, text: rawText, isOverLimit, upload: upload.phase });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canPost || isSubmitting) return;
    if (target.status === "vault" && unlockUnit.unit === null) {
      unlockUnit.reportProblem();
      return;
    }
    if (sourceProblem) {
      setShowSourceProblem(true);
      sourceUrlRef.current?.focus();
      return;
    }

    setIsSubmitting(true);
    setSubmitError(null);

    const submission = submissionFor(
      pendingSubmission.current,
      upload.phase === "ready" ? upload.uploadId : null,
      newIdempotencyKey
    );
    pendingSubmission.current = submission;

    const validPollOptions = showPoll
      ? pollOptions.map((o) => o.trim()).filter(Boolean)
      : [];

    const categorySlug = selectedCategory?.slug || "";

    const content = {
      title: title.trim(),
      caption: rawText.trim(),
      ...provenancePayload(provenance, provenanceDraft.sourceUrl),
      ...targetPayload(target, {
        membersOnly: destination.isMembersOnly,
        gallery: canEnterGallery && includeInGallery,
        unlockUnit: unlockUnit.unit,
      }),
    };

    try {
      const created = await createPost(
        {
          ...content,
          category_slug: categorySlug,
          image_upload_id: submission.uploadId,
          is_spoiler: isSpoiler,
          spoiler_threshold: isSpoiler ? spoilerThreshold : "",
          poll_options: validPollOptions.length >= 2 ? validPollOptions : undefined,
          poll_duration: validPollOptions.length >= 2 ? pollDuration : undefined,
        },
        submission.key
      );
      const published = {
        ...created,
        clan_slug: created.clan?.slug ?? null,
        vault_id: created.vault_id ?? null,
        unlock_unit: created.unlock_unit ?? null,
      };
      if (isEarlierVersion(published, content)) {
        toast.add({
          type: "info",
          title: "This post was already published",
          description: earlierVersionText(published, content),
        });
      }
    } catch (err) {
      setIsSubmitting(false);
      // They may have left the clan meanwhile: asking again makes the picker say so.
      if (content.clan_slug) destination.retry();
      if (isForVault) destination.retryVault(); // it may have been archived
      if (needsImageAgain(err)) {
        clearImage(); // keeps the gallery and provenance choices for the image they add next
        setSubmitError(IMAGE_AGAIN_MESSAGE);
      } else {
        setSubmitError(err instanceof Error ? err.message : "Failed to create post.");
      }
      return;
    }

    pendingSubmission.current = null;
    setIsSubmitting(false);
    router.push(target.status === "vault" ? vaultHref(target.clanSlug, target.vault.id) : "/feed");
  };

  const categoryPicker = (
    <div className="flex flex-col gap-1.5">
      <span className="hidden font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase lg:block">
        Category
      </span>
      <Popover open={openCategoryCombobox} onOpenChange={setOpenCategoryCombobox}>
        <PopoverTrigger
          aria-label="Category"
          aria-required="true"
          className={`inline-flex h-9 w-fit max-w-44 cursor-pointer items-center justify-between gap-2 rounded-[8px] border border-border/50 bg-secondary/40 px-3 text-xs font-medium transition-colors hover:bg-secondary/70 lg:h-10 lg:w-full lg:max-w-none lg:rounded-[10px] lg:text-sm ${
            selectedCategory ? "text-foreground" : "text-muted-foreground"
          }`}
        >
          <span className="truncate">{selectedCategory?.name || "Select"}</span>
          <ChevronDown className="size-3.5 shrink-0 text-muted-foreground lg:size-4" />
        </PopoverTrigger>
        <PopoverContent
          align="start"
          className="w-[240px] overflow-hidden rounded-[12px] border-border/70 bg-card p-0 shadow-2xl"
        >
          <Command className="bg-transparent">
            <CommandInput placeholder="Search Category..." className="h-9 text-xs" />
            <CommandList className="no-scrollbar max-h-56 p-1">
              <CommandEmpty className="py-3 text-center text-xs text-muted-foreground">
                No category found.
              </CommandEmpty>
              <CommandGroup>
                {categories.map((cat) => (
                  <CommandItem
                    key={cat.slug}
                    value={cat.name}
                    onSelect={() => handleSelectCategory(cat)}
                    className="flex cursor-pointer items-center justify-between rounded-[8px] px-2.5 py-2 text-xs font-medium text-foreground hover:bg-secondary"
                  >
                    <span>{cat.name}</span>
                    {selectedCategory?.slug === cat.slug && (
                      <Check className="ml-auto size-3.5 text-primary" />
                    )}
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  );

  // SVG Circular Ring Progress calculations
  const radius = 10;
  const circumference = 2 * Math.PI * radius;
  const progressRatio = Math.min(charCount / MAX_CAPTION_CHARS, 1);
  const strokeDashoffset = circumference - progressRatio * circumference;

  return (
    <form onSubmit={handleSubmit} className="mx-auto flex w-full max-w-5xl flex-col gap-4 sm:gap-6">
      {/* 1. Compact Sticky Top Bar (flush at top on mobile) */}
      <div className="sticky top-0 z-10 -mx-4 border-b border-border/50 bg-background/95 px-4 py-2.5 backdrop-blur-md sm:-mx-6 sm:px-6 md:top-21 lg:mx-0 lg:px-0">
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={() => router.back()}
              className="-ml-1.5 flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-[8px] text-muted-foreground transition-colors hover:bg-secondary/80 hover:text-foreground"
              aria-label="Go back"
            >
              <X className="size-5" />
            </button>
            <h1 className="truncate font-heading text-lg font-black tracking-tight text-foreground sm:text-xl">
              Create post
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-3">
            {/* Circular Character Counter Ring */}
            <div
              className="flex items-center gap-1.5"
              aria-label={`${charCount} of ${MAX_CAPTION_CHARS} characters`}
            >
              <div className="relative flex size-6 items-center justify-center">
                <svg className="size-6 -rotate-90" viewBox="0 0 24 24" aria-hidden="true">
                  <circle
                    cx="12"
                    cy="12"
                    r={radius}
                    className="stroke-secondary"
                    strokeWidth="2.5"
                    fill="none"
                  />
                  <circle
                    cx="12"
                    cy="12"
                    r={radius}
                    className={`transition-all duration-150 ${
                      isOverLimit
                        ? "stroke-destructive"
                        : isNearLimit
                          ? "stroke-accent"
                          : "stroke-primary"
                    }`}
                    strokeWidth="2.5"
                    strokeDasharray={circumference}
                    strokeDashoffset={strokeDashoffset}
                    strokeLinecap="round"
                    fill="none"
                  />
                </svg>
              </div>
              {isNearLimit && (
                <span
                  className={`text-xs font-semibold tabular-nums ${
                    isOverLimit ? "text-destructive" : "text-accent"
                  }`}
                >
                  {MAX_CAPTION_CHARS - charCount}
                </span>
              )}
            </div>

            <Button
              type="submit"
              disabled={!canPost || isSubmitting}
              className={`h-9 rounded-[8px] border-0 px-5 font-heading text-sm font-bold shadow-sm transition-all ${
                canPost
                  ? "cursor-pointer text-primary-foreground hover:brightness-110 active:scale-95"
                  : "cursor-not-allowed bg-secondary text-muted-foreground/60 opacity-70"
              }`}
              style={canPost ? { background: "var(--gradient-btn)" } : undefined}
            >
              {isSubmitting ? "Posting..." : isUploading ? "Uploading…" : "Post"}
            </Button>
          </div>
        </div>

        {(submitError || imageProblem) && (
          <p
            role="alert"
            className="mt-2.5 rounded-[10px] border border-destructive/40 bg-destructive/10 px-3.5 py-2.5 text-xs text-foreground sm:text-sm"
          >
            {submitError ?? imageProblem}
          </p>
        )}
      </div>

      {/* Hidden File Input */}
      <input
        ref={fileInputRef}
        type="file"
        accept={IMAGE_ACCEPT}
        onChange={handleFileChange}
        className="hidden"
        aria-label="Upload media"
      />

      {/* 2. Balanced Two-Column Layout on Desktop, Single Writing Canvas on Mobile */}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-x-10 lg:gap-y-0">
        {/* Destination + Category: single DOM block — side-by-side row on mobile, stacked at top of right sidebar on desktop */}
        <div className="flex min-w-0 flex-col gap-3 lg:col-start-2 lg:row-start-1 lg:border-l lg:border-border/50 lg:pb-5 lg:pl-8">
          {isForVault && (
            <VaultTargetFields
              target={target}
              error={destination.vaultError}
              onRetry={destination.retryVault}
              unlockUnit={unlockUnit.text}
              onUnlockUnitChange={unlockUnit.change}
              showProblem={unlockUnit.showProblem}
              disabled={isSubmitting}
            />
          )}
          {destination.hasClans && !isForVault ? (
            <PostTargetPicker
              target={target}
              clan={destination.clan}
              isKnown={destination.isKnown}
              isSuspended={destination.isSuspended}
              isError={destination.isError}
              onRetry={destination.retry}
              onPickPublic={destination.pickPublic}
              onPickClan={destination.pickClan}
              isMembersOnly={destination.isMembersOnly}
              onMembersOnlyChange={destination.setMembersOnly}
              besideTarget={categoryPicker}
              disabled={isSubmitting}
            />
          ) : (
            categoryPicker
          )}
        </div>

        {/* Primary Writing Canvas */}
        <section className="flex min-w-0 flex-col gap-3 sm:gap-4 lg:col-start-1 lg:row-span-2 lg:row-start-1">
          {/* Borderless Title Input */}
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Title"
            maxLength={120}
            required
            className="w-full border-0 bg-transparent p-0 font-heading text-xl font-black tracking-tight text-foreground placeholder:text-muted-foreground/40 focus:ring-0 focus:outline-none sm:text-3xl"
          />

          {/* Borderless Fluid Body Canvas */}
          <textarea
            ref={textareaRef}
            value={rawText}
            onChange={handleTextChange}
            placeholder="What do you want to talk about or hype up?"
            maxLength={MAX_CAPTION_CHARS + 20}
            className="custom-scrollbar w-full max-h-[340px] min-h-[84px] resize-none overflow-y-auto border-0 bg-transparent p-0 text-sm leading-relaxed break-words text-foreground [field-sizing:content] placeholder:text-muted-foreground/45 focus:ring-0 focus:outline-none sm:min-h-[140px] sm:text-base"
            autoFocus
          />

          {/* Inline Image Preview (never flips columns sideways) */}
          {image && (
            <PostImageAttachment
              previewUrl={image.previewUrl}
              fileName={image.file.name}
              fileSize={`${(image.file.size / (1024 * 1024)).toFixed(2)} MB`}
              upload={upload}
              spoilerFor={isSpoiler ? spoilerThreshold : null}
              disabled={isSubmitting}
              onOpenPreview={() => setIsImagePreviewOpen(true)}
              onReplace={() => fileInputRef.current?.click()}
              onRemove={handleRemoveImage}
              onRetry={imageUpload.retry}
            />
          )}

          {/* Poll Builder */}
          {showPoll && (
            <div className="flex flex-col gap-3 rounded-[12px] border border-border/50 bg-secondary/25 p-4 animate-in fade-in-50 duration-200">
              <div className="flex items-center justify-between gap-2">
                <span className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                  Poll options
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setShowPoll(false);
                    setPollOptions(["", ""]);
                  }}
                  className="cursor-pointer text-xs font-medium text-muted-foreground transition-colors hover:text-destructive"
                >
                  Remove poll
                </button>
              </div>

              <div className="flex flex-col gap-2">
                {pollOptions.map((opt, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <input
                      type="text"
                      value={opt}
                      onChange={(e) => {
                        const next = [...pollOptions];
                        next[idx] = e.target.value;
                        setPollOptions(next);
                      }}
                      placeholder={`Option ${idx + 1}`}
                      maxLength={80}
                      className="min-h-[40px] flex-1 rounded-[10px] border border-border/50 bg-background/60 px-3.5 text-sm text-foreground placeholder:text-muted-foreground/50 focus:border-primary/60 focus:outline-none"
                    />
                    {pollOptions.length > 2 && (
                      <button
                        type="button"
                        onClick={() => setPollOptions(pollOptions.filter((_, i) => i !== idx))}
                        className="flex size-9 cursor-pointer items-center justify-center rounded-[8px] text-muted-foreground transition-colors hover:bg-secondary hover:text-destructive"
                        aria-label={`Remove option ${idx + 1}`}
                      >
                        <X className="size-4" />
                      </button>
                    )}
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between gap-3 pt-1">
                {pollOptions.length < 4 ? (
                  <button
                    type="button"
                    onClick={() => setPollOptions([...pollOptions, ""])}
                    className="min-h-[34px] cursor-pointer rounded-[8px] bg-secondary/70 px-3 text-xs font-medium text-foreground transition-colors hover:bg-secondary"
                  >
                    + Add option
                  </button>
                ) : (
                  <span className="text-[11px] text-muted-foreground">Max 4 options</span>
                )}

                <Select value={pollDuration} onValueChange={(val) => val && setPollDuration(val)}>
                  <SelectTrigger className="h-9 w-auto rounded-[8px] border-border/50 bg-secondary/70 px-3 text-xs">
                    <SelectValue placeholder="Duration" />
                  </SelectTrigger>
                  <SelectContent
                    align="end"
                    className="z-50 rounded-[10px] border-border/80 bg-card p-1 shadow-xl"
                  >
                    <SelectItem value="1 day" className="cursor-pointer rounded-[6px] px-2.5 py-1.5 text-xs">
                      1 day
                    </SelectItem>
                    <SelectItem value="3 days" className="cursor-pointer rounded-[6px] px-2.5 py-1.5 text-xs">
                      3 days
                    </SelectItem>
                    <SelectItem value="7 days" className="cursor-pointer rounded-[6px] px-2.5 py-1.5 text-xs">
                      7 days
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          )}

          {/* Slim Attachment Toolbar */}
          <div className="flex flex-wrap items-center gap-1.5 border-t border-border/50 pt-3">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isSubmitting}
              className={`inline-flex h-9 cursor-pointer items-center gap-2 rounded-[8px] px-3 text-xs font-medium transition-colors ${
                image
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:bg-secondary/70 hover:text-foreground"
              }`}
            >
              <ImageIcon className="size-4" />
              <span>{image ? "Change Image" : "Image"}</span>
            </button>

            {!isForVault && (
              <button
                type="button"
                onClick={() => setHasSpoilerMark((prev) => !prev)}
                aria-pressed={isSpoiler}
                className={`inline-flex h-9 cursor-pointer items-center gap-2 rounded-[8px] px-3 text-xs font-medium transition-colors ${
                  isSpoiler
                    ? "bg-primary/15 text-primary"
                    : "text-muted-foreground hover:bg-secondary/70 hover:text-foreground"
                }`}
              >
                <ShieldAlert className="size-4" />
                <span>Spoiler</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setShowPoll((prev) => !prev)}
              aria-pressed={showPoll}
              className={`inline-flex h-9 cursor-pointer items-center gap-2 rounded-[8px] px-3 text-xs font-medium transition-colors ${
                showPoll
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:bg-secondary/70 hover:text-foreground"
              }`}
            >
              <BarChart2 className="size-4" />
              <span>Poll</span>
            </button>
          </div>
        </section>

        {/* Conditional Secondary Settings (Spoiler threshold, Provenance, Apex Gallery) */}
        {(isSpoiler ||
          image ||
          canEnterGallery ||
          (!isForVault && needsAiCategory(selectedCategory, hasUsableImage, provenance))) && (
          <aside
            aria-label="Post details"
            className="flex min-w-0 flex-col divide-y divide-border/50 border-t border-border/50 pt-4 lg:col-start-2 lg:row-start-2 lg:border-l lg:border-border/50 lg:pt-5 lg:pl-8"
          >
            {/* Spoiler Threshold */}
            {isSpoiler && (
              <div className="flex flex-col gap-2 py-4 first:pt-0 animate-in fade-in-50 duration-200">
                <span className="flex items-center gap-1.5 font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                  <Sparkles className="size-3.5 text-accent" />
                  Safe for viewers up to
                </span>
                <Select
                  value={spoilerThreshold}
                  onValueChange={(val) => val && setSpoilerThreshold(val)}
                >
                  <SelectTrigger className="h-10 w-full rounded-[10px] border-border/50 bg-secondary/40 px-3 text-xs">
                    <SelectValue placeholder="Select episode threshold" />
                  </SelectTrigger>
                  <SelectContent
                    align="start"
                    className="z-50 rounded-[10px] border-border/80 bg-card p-1 shadow-xl"
                  >
                    {SPOILER_SAFE_OPTIONS.map((opt) => (
                      <SelectItem
                        key={opt}
                        value={opt}
                        className="cursor-pointer rounded-[6px] px-2.5 py-1.5 text-xs"
                      >
                        {opt}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}

            {/* Image Provenance */}
            {image && (
              <div className="py-4 first:pt-0">
                <ProvenancePicker
                  value={provenance}
                  onValueChange={(choice) => setProvenanceDraft((draft) => ({ ...draft, choice }))}
                  sourceUrl={provenanceDraft.sourceUrl}
                  onSourceUrlChange={(sourceUrl) => {
                    setProvenanceDraft((draft) => ({ ...draft, sourceUrl }));
                    setShowSourceProblem(false);
                  }}
                  onSourceUrlBlur={() => setShowSourceProblem(provenanceDraft.sourceUrl !== "")}
                  sourceUrlError={showSourceProblem ? sourceProblem : null}
                  sourceUrlRef={sourceUrlRef}
                  aiMetadataDetected={aiMetadataDetected}
                  disabled={isSubmitting}
                />
              </div>
            )}

            {/* Apex Gallery Eligibility */}
            {(canEnterGallery ||
              (!isForVault && needsAiCategory(selectedCategory, hasUsableImage, provenance))) && (
              <div className="flex flex-col gap-2 py-4 first:pt-0">
                {canEnterGallery && (
                  <ApexGallerySwitch
                    checked={includeInGallery}
                    onCheckedChange={setIncludeInGallery}
                    blockedReason={
                      destination.isMembersOnly
                        ? "Members-only posts can’t enter the Apex Gallery."
                        : undefined
                    }
                    disabled={isSubmitting}
                  />
                )}
                {!isForVault && needsAiCategory(selectedCategory, hasUsableImage, provenance) && (
                  <p className="text-xs text-muted-foreground">
                    AI work can enter the Apex Gallery only in AI categories.
                  </p>
                )}
              </div>
            )}
          </aside>
        )}
      </div>

      {/* Full-Image Lightbox Dialog */}
      <Dialog open={isImagePreviewOpen} onOpenChange={setIsImagePreviewOpen}>
        <DialogContent className="w-[95vw] max-w-4xl rounded-[16px] border-border/60 bg-background/95 p-2 sm:p-4">
          <DialogTitle className="sr-only">
            {image?.file.name ?? "Full image preview"}
          </DialogTitle>
          {image && (
            <div className="relative h-[75vh] max-h-[800px] w-full">
              <Image
                src={image.previewUrl}
                alt={image.file.name}
                fill
                className="object-contain"
                unoptimized
              />
            </div>
          )}
        </DialogContent>
      </Dialog>
    </form>
  );
}
