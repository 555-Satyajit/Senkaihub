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
        if (cats.length > 0) setSelectedCategory(cats[0]);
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
    hasTarget && canSubmitPost({ title, text: rawText, isOverLimit, upload: upload.phase });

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

  // SVG Circular Ring Progress calculations
  const radius = 10;
  const circumference = 2 * Math.PI * radius;
  const progressRatio = Math.min(charCount / MAX_CAPTION_CHARS, 1);
  const strokeDashoffset = circumference - progressRatio * circumference;

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-5xl mx-auto flex flex-col gap-6 sm:gap-8">
      {/* 1. Top Action Bar — sticky on mobile so Post is always reachable */}
      <div className="sticky top-16 z-10 bg-background/95 md:top-21 backdrop-blur-sm py-3 sm:py-4 border-b border-border/40">
        <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => router.back()}
            className="min-w-[44px] min-h-[44px] -ml-2 rounded-full hover:bg-secondary/80 flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
            aria-label="Go back"
          >
            <X className="w-5 h-5" />
          </button>
          <div>
            <h1 className="font-heading font-bold text-lg sm:text-xl text-foreground tracking-tight">
              Create Post
            </h1>
            <p className="text-xs text-muted-foreground hidden sm:block">
              Share artwork, clips, or strategies with your clan
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Circular Character Counter Ring */}
          <div className="flex items-center gap-1.5" aria-label={`${charCount} of ${MAX_CAPTION_CHARS} characters`}>
            <div className="relative w-6 h-6 flex items-center justify-center">
              <svg className="w-6 h-6 -rotate-90" viewBox="0 0 24 24" aria-hidden="true">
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
              <span className={`text-xs font-semibold tabular-nums ${isOverLimit ? "text-destructive" : "text-accent"}`}>
                {MAX_CAPTION_CHARS - charCount}
              </span>
            )}
          </div>

          <Button
            type="submit"
            disabled={!canPost || isSubmitting}
            className={`min-h-[40px] px-6 rounded-full font-heading font-bold text-sm shadow-sm transition-all border-0 cursor-pointer ${
              canPost
                ? "text-primary-foreground hover:brightness-110 active:scale-95"
                : "bg-secondary text-muted-foreground/50 opacity-60 cursor-not-allowed"
            }`}
            style={canPost ? { background: "var(--gradient-btn)" } : undefined}
          >
            {isSubmitting ? "Posting..." : isUploading ? "Uploading…" : "Post"}
          </Button>
        </div>
        </div>

        {/* In the sticky bar, so it's seen wherever the page is scrolled to. */}
        {(submitError || imageProblem) && (
          <p role="alert" className="mt-3 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-foreground">
            {submitError ?? imageProblem}
          </p>
        )}
      </div>

      {/* 2. Airy Layout: Single-column when text-only, Two-column when media is attached */}
      <div className={`grid grid-cols-1 gap-6 lg:gap-12 items-start ${image ? "lg:grid-cols-[1.1fr_0.9fr]" : "max-w-2xl w-full mx-auto"}`}>
        {/* Hidden File Input */}
        <input
          ref={fileInputRef}
          type="file"
          accept={IMAGE_ACCEPT}
          onChange={handleFileChange}
          className="hidden"
          aria-label="Upload media"
        />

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

        {/* Writing & Metadata Column (First on mobile, Right on desktop) */}
        <div className="flex flex-col gap-5 min-w-0 order-1 lg:order-2">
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
          {destination.hasClans && !isForVault && (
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
              disabled={isSubmitting}
            />
          )}

          {/* Pill Selectors Row */}
          <div className="flex items-center gap-2 flex-wrap">
              {/* Classification Combobox */}
              <Popover open={openCategoryCombobox} onOpenChange={setOpenCategoryCombobox}>
                <PopoverTrigger
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 py-1.5 rounded-full bg-secondary/70 hover:bg-secondary text-xs font-medium text-foreground transition-colors cursor-pointer"
                >
                  <span className="truncate max-w-[150px]">{selectedCategory?.name || "Select Category"}</span>
                  <ChevronDown className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
                </PopoverTrigger>
                <PopoverContent align="start" className="w-[230px] p-0 bg-card border-border/70 shadow-2xl rounded-xl overflow-hidden">
                  <Command className="bg-transparent">
                    <CommandInput placeholder="Search Category..." className="h-8 text-xs" />
                    <CommandList className="max-h-52 no-scrollbar p-1">
                      <CommandEmpty className="text-xs text-muted-foreground py-3 text-center">
                        No category found.
                      </CommandEmpty>
                      <CommandGroup>
                        {categories.map((cat) => (
                          <CommandItem
                            key={cat.slug}
                            value={cat.name}
                            onSelect={() => handleSelectCategory(cat)}
                            className="text-xs font-medium cursor-pointer rounded-lg px-2.5 py-1.5 hover:bg-secondary text-foreground flex items-center justify-between"
                          >
                            <span>{cat.name}</span>
                            {selectedCategory?.slug === cat.slug && (
                              <Check className="w-3.5 h-3.5 text-primary ml-auto" />
                            )}
                          </CommandItem>
                        ))}
                      </CommandGroup>
                    </CommandList>
                  </Command>
                </PopoverContent>
              </Popover>
            </div>

        {/* Post Title (Required) */}
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Title"
          maxLength={120}
          required
          className="w-full bg-transparent border-0 p-0 font-heading font-bold text-xl sm:text-2xl text-foreground placeholder:text-muted-foreground/40 focus:outline-none focus:ring-0"
        />

        {/* Natural Full Canvas Textarea */}
        <textarea
          ref={textareaRef}
          value={rawText}
          onChange={handleTextChange}
          placeholder="What do you want to talk about or hype up?"
          maxLength={MAX_CAPTION_CHARS + 20}
          className="w-full [field-sizing:content] min-h-[140px] max-h-[340px] bg-transparent border-0 p-0 text-base sm:text-lg text-foreground placeholder:text-muted-foreground/45 focus:outline-none focus:ring-0 leading-relaxed resize-none mt-1 custom-scrollbar overflow-y-auto break-words"
          autoFocus
        />

        {showPoll && (
          <div className="flex flex-col gap-3 rounded-2xl bg-secondary/25 border border-border/50 p-4 animate-in fade-in-50 duration-200">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">Poll Options</span>
              <button
                type="button"
                onClick={() => {
                  setShowPoll(false);
                  setPollOptions(["", ""]);
                }}
                className="text-xs text-muted-foreground hover:text-destructive transition-colors cursor-pointer"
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
                    className="flex-1 min-h-[40px] rounded-xl bg-background/60 border border-border/50 px-3.5 text-sm text-foreground placeholder:text-muted-foreground/50 focus:outline-none focus:border-primary/60"
                  />
                  {pollOptions.length > 2 && (
                    <button
                      type="button"
                      onClick={() => setPollOptions(pollOptions.filter((_, i) => i !== idx))}
                      className="min-w-[36px] min-h-[36px] rounded-full hover:bg-secondary flex items-center justify-center text-muted-foreground hover:text-destructive transition-colors cursor-pointer"
                      aria-label={`Remove option ${idx + 1}`}
                    >
                      <X className="w-4 h-4" />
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
                  className="min-h-[36px] px-3 rounded-full text-xs font-medium bg-secondary/70 hover:bg-secondary text-foreground transition-colors cursor-pointer"
                >
                  + Add option
                </button>
              ) : (
                <span className="text-[11px] text-muted-foreground">Max 4 options</span>
              )}

              <Select value={pollDuration} onValueChange={(val) => val && setPollDuration(val)}>
                <SelectTrigger className="h-9 text-xs bg-secondary/70 border-border/50 rounded-full px-3.5 w-auto">
                  <SelectValue placeholder="Duration" />
                </SelectTrigger>
                <SelectContent align="end" className="bg-card border-border/80 shadow-xl rounded-lg p-1 z-50">
                  <SelectItem value="1 day" className="text-xs rounded-md px-2.5 py-1.5 cursor-pointer">1 day</SelectItem>
                  <SelectItem value="3 days" className="text-xs rounded-md px-2.5 py-1.5 cursor-pointer">3 days</SelectItem>
                  <SelectItem value="7 days" className="text-xs rounded-md px-2.5 py-1.5 cursor-pointer">7 days</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        )}

        {/* Composer Toolbar — Image, Spoiler, Poll */}
        <div className="flex flex-col gap-3 pt-3 border-t border-border/40">
          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isSubmitting}
              className={`inline-flex items-center gap-2 min-h-[40px] px-3.5 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                image
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:text-foreground hover:bg-secondary/70"
              }`}
            >
              <ImageIcon className="w-4 h-4" />
              <span>{image ? "Change Image" : "Image"}</span>
            </button>

            {!isForVault && (
              <button
                type="button"
                onClick={() => setHasSpoilerMark((prev) => !prev)}
                aria-pressed={isSpoiler}
                className={`inline-flex items-center gap-2 min-h-[40px] px-3.5 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                  isSpoiler
                    ? "bg-primary/15 text-primary"
                    : "text-muted-foreground hover:text-foreground hover:bg-secondary/70"
                }`}
              >
                <ShieldAlert className="w-4 h-4" />
                <span>Spoiler</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setShowPoll((prev) => !prev)}
              aria-pressed={showPoll}
              className={`inline-flex items-center gap-2 min-h-[40px] px-3.5 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                showPoll
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:text-foreground hover:bg-secondary/70"
              }`}
            >
              <BarChart2 className="w-4 h-4" />
              <span>Poll</span>
            </button>
          </div>

          {isSpoiler && (
            <div className="flex items-center justify-between gap-3 pt-1 animate-in fade-in-50 duration-200">
              <span className="text-xs text-muted-foreground flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-accent" />
                Safe for viewers up to:
              </span>
              <Select value={spoilerThreshold} onValueChange={(val) => val && setSpoilerThreshold(val)}>
                <SelectTrigger className="h-9 text-xs bg-secondary/70 border-border/50 rounded-full px-3.5">
                  <SelectValue placeholder="Select episode threshold" />
                </SelectTrigger>
                <SelectContent align="end" className="bg-card border-border/80 shadow-xl rounded-lg p-1 z-50">
                  {SPOILER_SAFE_OPTIONS.map((opt) => (
                    <SelectItem key={opt} value={opt} className="text-xs rounded-md px-2.5 py-1.5 cursor-pointer">
                      {opt}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}

          {image && (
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
          )}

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
        </div>
      </div>
      {/* Full-Image Lightbox Dialog */}
      <Dialog open={isImagePreviewOpen} onOpenChange={setIsImagePreviewOpen}>
        <DialogContent className="max-w-4xl w-[95vw] p-2 sm:p-4 bg-background/95 border-border/60 rounded-2xl">
          <DialogTitle className="sr-only">
            {image?.file.name ?? "Full image preview"}
          </DialogTitle>
          {image && (
            <div className="relative w-full h-[75vh] max-h-[800px]">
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
