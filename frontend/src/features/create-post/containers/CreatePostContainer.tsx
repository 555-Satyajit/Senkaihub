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
import { Progress } from "@/components/ui/progress";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Attachment,
  AttachmentContent,
  AttachmentDescription,
  AttachmentMedia,
  AttachmentTitle,
  AttachmentAction,
  AttachmentActions,
} from "@/components/ui/attachment";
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
  CLAN_DESTINATIONS, 
  POST_CLASSIFICATIONS, 
  PostClassification,
  POPULAR_TAGS
} from "../model/create-post-types";
import { PostCategory } from "@/features/feed/model/feed-types";
import { newIdempotencyKey } from "@/lib/idempotency";
import {
  createPost,
  fetchPostCategories,
  uploadPostImage,
  type ApiPostCategory,
  type UploadedPostImage,
} from "../api/create-post-api";
import { ApexGallerySwitch } from "../components/ApexGallerySwitch";
import { canEnterApexGallery } from "../model/apex-gallery";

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

export function CreatePostContainer() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const [title, setTitle] = useState("");
  const [rawText, setRawText] = useState("");
  const [selectedClan, setSelectedClan] = useState<string>("Public Feed (All Clans)");
  const [openClanCombobox, setOpenClanCombobox] = useState(false);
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
  const [imageUrl, setImageUrl] = useState<string>("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [fileName, setFileName] = useState<string>("");
  const [fileSize, setFileSize] = useState<string>("");
  const [isSpoiler, setIsSpoiler] = useState(false);
  const [spoilerThreshold, setSpoilerThreshold] = useState(SPOILER_SAFE_OPTIONS[2]);
  const [includeInGallery, setIncludeInGallery] = useState(false);
  const [showPoll, setShowPoll] = useState(false);
  const [pollOptions, setPollOptions] = useState<string[]>(["", ""]);
  const [pollDuration, setPollDuration] = useState("1 day");
  const [isImagePreviewOpen, setIsImagePreviewOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const pendingSubmission = useRef<{
    key: string;
    file: File | null;
    upload: UploadedPostImage | null;
  } | null>(null);

  const charCount = rawText.length;
  const isNearLimit = charCount >= MAX_CAPTION_CHARS - 50;
  const isOverLimit = charCount > MAX_CAPTION_CHARS;
  const canEnterGallery = canEnterApexGallery(selectedCategory, imageUrl);

  const handleSelectCategory = (cat: ApiPostCategory) => {
    setSelectedCategory(cat);
    setOpenCategoryCombobox(false);
    if (!canEnterApexGallery(cat, imageUrl)) {
      setIncludeInGallery(false);
    }
  };

  const handleRemoveImage = () => {
    setImageUrl("");
    setImageFile(null);
    setFileName("");
    setFileSize("");
    setIncludeInGallery(false);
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
    if (e.target.files?.[0]) {
      const file = e.target.files[0];
      setImageFile(file);
      setFileName(file.name);
      setFileSize(`${(file.size / (1024 * 1024)).toFixed(2)} MB`);
      const reader = new FileReader();
      reader.onload = (ev) => {
        if (typeof ev.target?.result === "string") {
          setImageUrl(ev.target.result);
        }
      };
      reader.readAsDataURL(file);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || (!rawText.trim() && !imageUrl) || isOverLimit) return;

    setIsSubmitting(true);
    setSubmitError(null);

    // One idempotency key per post attempt; a retry reuses it (and the already-uploaded image)
    // so a timeout followed by "Post" again can't create a duplicate or orphan another upload.
    if (!pendingSubmission.current || pendingSubmission.current.file !== imageFile) {
      pendingSubmission.current = { key: newIdempotencyKey(), file: imageFile, upload: null };
    }
    const pending = pendingSubmission.current;

    const validPollOptions = showPoll
      ? pollOptions.map((o) => o.trim()).filter(Boolean)
      : [];

    const categorySlug = selectedCategory?.slug || "";
    const clanName = selectedClan.startsWith("Public Feed") ? null : selectedClan;

    let finalImageUrl = imageUrl && !imageUrl.startsWith("data:") ? imageUrl : "";
    let finalThumbUrl = "";
    let finalBlurDataUrl = "";
    try {
      if (imageFile) {
        if (!pending.upload) {
          setUploadProgress(35);
          pending.upload = await uploadPostImage(imageFile);
        }
        finalImageUrl = pending.upload.url;
        finalThumbUrl = pending.upload.thumbnail_url;
        finalBlurDataUrl = pending.upload.blur_data_url;
        setUploadProgress(100);
      }
      await createPost(
        {
          title: title.trim(),
          caption: rawText.trim(),
          category_slug: categorySlug,
          clan_name: clanName,
          image_url: finalImageUrl || null,
          thumbnail_url: finalThumbUrl || null,
          blur_data_url: finalBlurDataUrl,
          is_spoiler: isSpoiler,
          include_in_gallery: canEnterGallery && includeInGallery,
          spoiler_threshold: isSpoiler ? spoilerThreshold : "",
          poll_options: validPollOptions.length >= 2 ? validPollOptions : undefined,
          poll_duration: validPollOptions.length >= 2 ? pollDuration : undefined,
        },
        pending.key
      );
    } catch (err) {
      setIsSubmitting(false);
      setSubmitError(err instanceof Error ? err.message : "Failed to create post.");
      return;
    }

    pendingSubmission.current = null;
    setIsSubmitting(false);
    router.push("/feed");
  };

  const canPost = Boolean(title.trim() && (rawText.trim() || imageUrl) && !isOverLimit);

  // SVG Circular Ring Progress calculations
  const radius = 10;
  const circumference = 2 * Math.PI * radius;
  const progressRatio = Math.min(charCount / MAX_CAPTION_CHARS, 1);
  const strokeDashoffset = circumference - progressRatio * circumference;

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-5xl mx-auto flex flex-col gap-6 sm:gap-8">
      {/* 1. Top Action Bar — sticky on mobile so Post is always reachable */}
      <div className="sticky top-0 z-10 bg-background/95 backdrop-blur-sm flex items-center justify-between gap-4 py-3 sm:py-4 border-b border-border/40">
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
            {isSubmitting ? "Posting..." : "Post"}
          </Button>
        </div>
      </div>

      {submitError && (
        <div role="alert" className="rounded-xl bg-destructive/10 border border-destructive/30 px-4 py-3 text-sm text-destructive">
          {submitError}
        </div>
      )}

      {/* 2. Airy Layout: Single-column when text-only, Two-column when media is attached */}
      <div className={`grid grid-cols-1 gap-6 lg:gap-12 items-start ${imageUrl ? "lg:grid-cols-[1.1fr_0.9fr]" : "max-w-2xl w-full mx-auto"}`}>
        {/* Hidden File Input */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          onChange={handleFileChange}
          className="hidden"
          aria-label="Upload media"
        />

        {/* Media Preview Stage (Only shown when an image is selected) */}
        {imageUrl && (
          <div className="flex flex-col gap-3 min-w-0 order-2 lg:order-1">
            <div className="relative group rounded-2xl overflow-hidden bg-secondary/40">
              <button
                type="button"
                onClick={() => setIsImagePreviewOpen(true)}
                className="relative w-full aspect-[4/3] sm:aspect-[16/11] block cursor-zoom-in"
                aria-label="View full image"
              >
                <Image
                  src={imageUrl}
                  alt={fileName || "Post media preview"}
                  fill
                  className={`object-cover transition-all ${isSpoiler ? "blur-md scale-105" : ""}`}
                  unoptimized
                />
                {isSpoiler && (
                  <div className="absolute inset-0 bg-background/70 backdrop-blur-sm flex flex-col items-center justify-center gap-1.5 text-center p-4">
                    <ShieldAlert className="w-7 h-7 text-primary" />
                    <span className="text-xs font-semibold text-foreground">
                      Spoiler Protected ({spoilerThreshold})
                    </span>
                  </div>
                )}
              </button>
              <div className="absolute inset-x-0 bottom-0 p-3 sm:p-4 bg-gradient-to-t from-background/90 via-background/50 to-transparent flex flex-col gap-2">
                {isSubmitting && imageFile && (
                  <Progress value={uploadProgress} className="h-1.5 w-full" />
                )}
                <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-medium text-foreground truncate">{fileName || "Selected image"}</p>
                  {fileSize && <p className="text-[11px] text-muted-foreground">{fileSize}</p>}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                    className="min-h-[36px] rounded-full text-xs cursor-pointer"
                  >
                    Replace
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={handleRemoveImage}
                    className="min-w-[36px] min-h-[36px] rounded-full bg-background/70 hover:bg-destructive hover:text-destructive-foreground cursor-pointer"
                    aria-label="Remove image"
                  >
                    <X className="w-4 h-4" />
                  </Button>
                </div>
                </div>
              </div>
            </div>

            <Attachment state={isSubmitting ? "uploading" : "done"} size="default" className="w-full border-border/50 bg-card/60">
              <AttachmentMedia variant="image">
                <Image
                  src={imageUrl}
                  alt={fileName || "Attached artwork"}
                  width={40}
                  height={40}
                  className="rounded-lg object-cover"
                  unoptimized
                />
              </AttachmentMedia>
              <AttachmentContent>
                <AttachmentTitle className="truncate font-semibold text-xs text-foreground">
                  {fileName || "image.webp"}
                </AttachmentTitle>
                <AttachmentDescription className="text-[11px] text-muted-foreground">
                  {isSubmitting ? "Uploading to R2..." : fileSize || "Ready to upload"}
                </AttachmentDescription>
              </AttachmentContent>
              <AttachmentActions>
                <AttachmentAction
                  aria-label="Remove attachment"
                  onClick={handleRemoveImage}
                  className="text-muted-foreground hover:text-destructive"
                >
                  <X className="w-4 h-4" />
                </AttachmentAction>
              </AttachmentActions>
            </Attachment>
          </div>
        )}

        {/* Writing & Metadata Column (First on mobile, Right on desktop) */}
        <div className="flex flex-col gap-5 min-w-0 order-1 lg:order-2">
          {/* Pill Selectors Row */}
          <div className="flex items-center gap-2 flex-wrap">
            <Popover open={openClanCombobox} onOpenChange={setOpenClanCombobox}>
              <PopoverTrigger
                className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 py-1.5 rounded-full bg-secondary/70 hover:bg-secondary text-xs font-medium text-foreground transition-colors cursor-pointer"
              >
                <span className="truncate max-w-[150px]">{selectedClan}</span>
                <ChevronDown className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
              </PopoverTrigger>
              <PopoverContent align="start" className="w-[230px] p-0 bg-card border-border/70 shadow-xl rounded-xl overflow-hidden">
                <Command className="bg-transparent">
                  <CommandInput placeholder="Search Clan..." className="h-9 text-xs" />
                  <CommandList className="max-h-52 no-scrollbar p-1">
                    <CommandEmpty className="text-xs text-muted-foreground py-3 text-center">
                      No Clan found.
                    </CommandEmpty>
                      <CommandGroup>
                        {["Public Feed (All Clans)"].map((clan) => (
                          <CommandItem
                            key={clan}
                            value={clan}
                            onSelect={() => {
                              setSelectedClan(clan);
                              setOpenClanCombobox(false);
                            }}
                            className="text-xs font-medium cursor-pointer rounded-lg px-2.5 py-1.5 hover:bg-secondary text-foreground flex items-center justify-between"
                          >
                            <span>{clan}</span>
                            {selectedClan === clan && (
                              <Check className="w-3.5 h-3.5 text-primary ml-auto" />
                            )}
                          </CommandItem>
                        ))}
                      </CommandGroup>
                    </CommandList>
                  </Command>
                </PopoverContent>
              </Popover>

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

        {/* Error Alert if local storage write failed */}
        {submitError && (
          <div className="mx-4 sm:mx-6 mt-3 p-3 rounded-xl bg-destructive/15 border border-destructive/40 text-destructive text-xs font-medium flex items-center justify-between">
            <span>{submitError}</span>
            <button
              type="button"
              onClick={() => setSubmitError(null)}
              className="text-destructive font-bold text-xs underline ml-2 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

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
              className={`inline-flex items-center gap-2 min-h-[40px] px-3.5 py-2 rounded-full text-xs font-medium transition-colors cursor-pointer ${
                imageUrl
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:text-foreground hover:bg-secondary/70"
              }`}
            >
              <ImageIcon className="w-4 h-4" />
              <span>{imageUrl ? "Change Image" : "Image"}</span>
            </button>

            <button
              type="button"
              onClick={() => setIsSpoiler((prev) => !prev)}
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

          {canEnterGallery && (
            <ApexGallerySwitch
              checked={includeInGallery}
              onCheckedChange={setIncludeInGallery}
              disabled={isSubmitting}
            />
          )}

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
        </div>
        </div>
      </div>
      {/* Full-Image Lightbox Dialog */}
      <Dialog open={isImagePreviewOpen} onOpenChange={setIsImagePreviewOpen}>
        <DialogContent className="max-w-4xl w-[95vw] p-2 sm:p-4 bg-background/95 border-border/60 rounded-2xl">
          <DialogTitle className="sr-only">
            {fileName || "Full image preview"}
          </DialogTitle>
          {imageUrl && (
            <div className="relative w-full h-[75vh] max-h-[800px]">
              <Image
                src={imageUrl}
                alt={fileName || "Full image preview"}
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
