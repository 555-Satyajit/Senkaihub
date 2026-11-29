"use client";

import { useState, useRef } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { 
  X, 
  ChevronDown, 
  Check, 
  ImageIcon, 
  ShieldAlert,
  Sparkles
} from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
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
  CLAN_DESTINATIONS, 
  POST_CLASSIFICATIONS, 
  PostClassification,
  POPULAR_TAGS
} from "../model/create-post-types";
import { sampleUserProfile } from "@/features/profile/model/profile-types";
import { prependLocalPost } from "@/features/feed/hooks/useInfiniteFeed";
import { PostItem, PostCategory } from "@/features/feed/model/feed-types";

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

const MAX_CAPTION_CHARS = 500;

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

  const [rawText, setRawText] = useState("");
  const [selectedClan, setSelectedClan] = useState<string>(CLAN_DESTINATIONS[0]);
  const [openClanCombobox, setOpenClanCombobox] = useState(false);
  const [classification, setClassification] = useState<PostClassification>("Fan Art & Illustrations");
  const [openCategoryCombobox, setOpenCategoryCombobox] = useState(false);
  const [imageUrl, setImageUrl] = useState<string>("");
  const [fileName, setFileName] = useState<string>("");
  const [fileSize, setFileSize] = useState<string>("");
  const [isSpoiler, setIsSpoiler] = useState(false);
  const [spoilerThreshold, setSpoilerThreshold] = useState(SPOILER_SAFE_OPTIONS[2]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const charCount = rawText.length;
  const isNearLimit = charCount >= MAX_CAPTION_CHARS - 50;
  const isOverLimit = charCount > MAX_CAPTION_CHARS;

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

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if ((!rawText.trim() && !imageUrl) || isOverLimit) return;

    setIsSubmitting(true);

    const extractedTags = rawText.match(/#[a-zA-Z0-9_]+/g) || ["#AnimeClan", "#SenkaiHub"];

    const cleanUsername = sampleUserProfile.handle.replace(/^@/, "") || "altersky";

    const newPost: PostItem = {
      id: `local-post-${Date.now()}`,
      author: {
        name: sampleUserProfile.name,
        username: cleanUsername,
        avatar: sampleUserProfile.avatar,
        clan: selectedClan,
        clanBadgeColor: "hsl(var(--primary))",
        verified: true,
      },
      category: mapClassificationToCategory(classification),
      animeTitle: "Solo Leveling: Arise",
      timeAgo: "Just now",
      imageUrl: imageUrl || "https://images.unsplash.com/photo-1578632767115-351597cf2477?w=1200&auto=format&fit=crop&q=80",
      caption: rawText.trim() || "Shared artwork with the clan!",
      hashtags: extractedTags,
      likesCount: 1,
      commentsCount: 0,
      clanPointsEarned: 50,
      viewsCount: "1",
      spoilerSafeFor: isSpoiler ? spoilerThreshold : undefined,
      topLikedBy: {
        username: cleanUsername,
        avatar: sampleUserProfile.avatar,
      },
      otherLikesCount: 0,
    };

    const success = prependLocalPost(newPost);
    if (!success) {
      setIsSubmitting(false);
      setSubmitError("Failed to save post. Your image might be too large for local browser storage. Please try a smaller image.");
      return;
    }

    setTimeout(() => {
      setIsSubmitting(false);
      router.push("/feed");
    }, 300);
  };

  const canPost = Boolean((rawText.trim() || imageUrl) && !isOverLimit);

  // SVG Circular Ring Progress calculations
  const radius = 10;
  const circumference = 2 * Math.PI * radius;
  const progressRatio = Math.min(charCount / MAX_CAPTION_CHARS, 1);
  const strokeDashoffset = circumference - progressRatio * circumference;

  return (
    <div className="w-full max-w-[620px] mx-auto min-h-[580px] bg-card sm:rounded-[28px] border border-border/70 shadow-2xl flex flex-col justify-between overflow-hidden">
      
      {/* 1. Header: Close + Counter + Post CTA */}
      <div className="h-14 px-4 sm:px-6 border-b border-border/50 flex items-center justify-between shrink-0">
        <button
          type="button"
          onClick={() => router.back()}
          className="w-9 h-9 rounded-full hover:bg-secondary flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
          aria-label="Close"
        >
          <X className="w-5 h-5" />
        </button>

        <h2 className="font-heading font-bold text-base text-foreground">
          Create Post
        </h2>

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
              <span className={`text-[11px] font-bold ${isOverLimit ? "text-destructive" : "text-accent"}`}>
                {MAX_CAPTION_CHARS - charCount}
              </span>
            )}
          </div>

          <Button
            type="button"
            onClick={handleSubmit}
            disabled={!canPost || isSubmitting}
            className={`h-8 px-5 rounded-full font-heading font-bold text-xs shadow-sm transition-all border-0 cursor-pointer ${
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

      {/* 2. Scrollable Body: Author + Category Pills + Pure Text Canvas */}
      <div className="flex-1 p-4 sm:p-6 flex flex-col gap-3 overflow-y-auto">
        
        {/* Author Header & Destination Dropdowns */}
        <div className="flex items-start gap-3">
          <Avatar className="w-10 h-10 rounded-full ring-2 ring-border/80 shrink-0 mt-0.5">
            <AvatarImage src={sampleUserProfile.avatar} alt={sampleUserProfile.name} />
            <AvatarFallback>AK</AvatarFallback>
          </Avatar>

          <div className="flex flex-col min-w-0 flex-1 gap-1.5">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="font-heading font-bold text-sm text-foreground">
                {sampleUserProfile.name}
              </span>
              <span className="w-1.5 h-1.5 rounded-full bg-primary shrink-0" />
              <span className="text-xs font-semibold text-primary truncate">
                {selectedClan}
              </span>
            </div>

            {/* Pill Selectors Row - Single Line Flow */}
            <div className="flex items-center gap-2 flex-wrap">
              {/* Clan Destination Combobox */}
              <Popover open={openClanCombobox} onOpenChange={setOpenClanCombobox}>
                <PopoverTrigger
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-secondary/90 hover:bg-secondary text-xs font-medium text-foreground border border-border/80 transition-colors cursor-pointer"
                >
                  <span className="truncate max-w-[140px]">{selectedClan}</span>
                  <ChevronDown className="w-3 h-3 text-muted-foreground shrink-0" />
                </PopoverTrigger>
                <PopoverContent align="start" className="w-[230px] p-0 bg-card border-border/70 shadow-2xl rounded-xl overflow-hidden">
                  <Command className="bg-transparent">
                    <CommandInput placeholder="Search Clan..." className="h-8 text-xs" />
                    <CommandList className="max-h-52 no-scrollbar p-1">
                      <CommandEmpty className="text-xs text-muted-foreground py-3 text-center">
                        No Clan found.
                      </CommandEmpty>
                      <CommandGroup>
                        {CLAN_DESTINATIONS.map((clan) => (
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
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-secondary/90 hover:bg-secondary text-xs font-medium text-foreground border border-border/80 transition-colors cursor-pointer"
                >
                  <span className="truncate max-w-[140px]">{classification}</span>
                  <ChevronDown className="w-3 h-3 text-muted-foreground shrink-0" />
                </PopoverTrigger>
                <PopoverContent align="start" className="w-[230px] p-0 bg-card border-border/70 shadow-2xl rounded-xl overflow-hidden">
                  <Command className="bg-transparent">
                    <CommandInput placeholder="Search Category..." className="h-8 text-xs" />
                    <CommandList className="max-h-52 no-scrollbar p-1">
                      <CommandEmpty className="text-xs text-muted-foreground py-3 text-center">
                        No category found.
                      </CommandEmpty>
                      <CommandGroup>
                        {POST_CLASSIFICATIONS.map((cat) => (
                          <CommandItem
                            key={cat}
                            value={cat}
                            onSelect={() => {
                              setClassification(cat);
                              setOpenCategoryCombobox(false);
                            }}
                            className="text-xs font-medium cursor-pointer rounded-lg px-2.5 py-1.5 hover:bg-secondary text-foreground flex items-center justify-between"
                          >
                            <span>{cat}</span>
                            {classification === cat && (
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
          </div>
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

        {/* Natural Full Canvas Textarea */}
        <textarea
          ref={textareaRef}
          value={rawText}
          onChange={handleTextChange}
          placeholder="What do you want to talk about or hype up?"
          maxLength={MAX_CAPTION_CHARS + 20}
          className="w-full flex-1 min-h-[140px] sm:min-h-[180px] bg-transparent border-0 p-0 text-base sm:text-lg text-foreground placeholder:text-muted-foreground/45 focus:outline-none focus:ring-0 leading-relaxed resize-none mt-2 custom-scrollbar overflow-y-auto"
          autoFocus
        />

        {/* Official Shadcn Attachment Component Card */}
        {imageUrl && (
          <div className="flex flex-col gap-2 mt-1">
            <Attachment state="done" size="default" className="w-full border-border/70 bg-card/90 shadow-md">
              <AttachmentMedia variant="image">
                <Image
                  src={imageUrl}
                  alt={fileName || "Attached artwork"}
                  width={40}
                  height={40}
                  className="rounded-lg object-cover"
                />
              </AttachmentMedia>
              <AttachmentContent>
                <AttachmentTitle className="truncate font-semibold text-xs sm:text-sm text-foreground">
                  {fileName || "anime_artwork.png"}
                </AttachmentTitle>
                <AttachmentDescription className="text-[11px] text-muted-foreground">
                  {fileSize || "Artwork · Ready to upload"}
                </AttachmentDescription>
              </AttachmentContent>
              <AttachmentActions>
                <AttachmentAction
                  aria-label="Remove attachment"
                  onClick={() => {
                    setImageUrl("");
                    setFileName("");
                    setFileSize("");
                    if (fileInputRef.current) {
                      fileInputRef.current.value = "";
                    }
                  }}
                  className="text-muted-foreground hover:text-destructive"
                >
                  <X className="w-4 h-4" />
                </AttachmentAction>
              </AttachmentActions>
            </Attachment>

            {/* Media Preview Box */}
            <div className="relative w-full h-[220px] sm:h-[260px] rounded-2xl overflow-hidden border border-border/70 bg-secondary/40 group">
              <Image
                src={imageUrl}
                alt="Attached artwork"
                fill
                className={`object-cover transition-all ${isSpoiler ? "blur-md scale-105" : ""}`}
              />
              {isSpoiler && (
                <div className="absolute inset-0 bg-background/80 backdrop-blur-sm flex flex-col items-center justify-center gap-1.5 text-center p-3">
                  <ShieldAlert className="w-7 h-7 text-primary" />
                  <span className="text-xs font-bold text-foreground">
                    Spoiler Protected (Safe for {spoilerThreshold})
                  </span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Quick Tags Row */}
        <div className="flex items-center gap-1.5 flex-wrap pt-2">
          {POPULAR_TAGS.slice(0, 5).map((tag) => (
            <button
              key={tag}
              type="button"
              onClick={() => handleAddPopularTag(tag)}
              className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-secondary/80 hover:bg-secondary text-muted-foreground hover:text-foreground border border-border/50 transition-colors cursor-pointer active:scale-95"
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      {/* 3. Bottom Action Tray ("Add to your post") */}
      <div className="border-t border-border/50 bg-secondary/20 p-3 sm:p-4 flex flex-col gap-3">
        <div className="flex items-center justify-between px-1">
          <span className="text-xs font-bold text-muted-foreground">
            Add to your post
          </span>
          <span className="text-[11px] text-muted-foreground">
            {charCount}/{MAX_CAPTION_CHARS} chars
          </span>
        </div>

        {/* Action Controls: Photo Tile + Shadcn Switch for Spoiler */}
        <div className="flex flex-col sm:flex-row gap-2.5">
          {/* Photo/Video Tile */}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex-1 flex items-center justify-between p-3 rounded-xl bg-card hover:bg-secondary/70 border border-border/60 transition-all text-left group cursor-pointer active:scale-[0.99]"
          >
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-blue-500/15 text-blue-400 flex items-center justify-center border border-blue-500/20">
                <ImageIcon className="w-4 h-4" />
              </div>
              <span className="font-heading font-semibold text-xs text-foreground">
                Photo/Artwork
              </span>
            </div>
            <span className="text-xs text-muted-foreground group-hover:text-foreground">
              {imageUrl ? "Replace" : "+"}
            </span>
          </button>

          {/* Spoiler Warning Container with Shadcn Switch */}
          <div
            className={`flex-1 flex items-center justify-between p-3 rounded-xl border transition-all ${
              isSpoiler
                ? "bg-primary/10 border-primary/40"
                : "bg-card border-border/60"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <div className={`w-8 h-8 rounded-lg flex items-center justify-center border ${
                isSpoiler ? "bg-primary/20 text-primary border-primary/30" : "bg-red-500/15 text-red-400 border-red-500/20"
              }`}>
                <ShieldAlert className="w-4 h-4" />
              </div>
              <div className="flex flex-col">
                <span className="font-heading font-semibold text-xs text-foreground">
                  Spoiler Blur
                </span>
                <span className="text-[10px] text-muted-foreground">
                  Protect clan members
                </span>
              </div>
            </div>

            {/* Official Shadcn Switch */}
            <Switch
              checked={isSpoiler}
              onCheckedChange={setIsSpoiler}
              aria-label="Toggle spoiler protection"
            />
          </div>
        </div>

        {/* If spoiler is enabled, show the Spoiler Episode Threshold Selector */}
        {isSpoiler && (
          <div className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-card border border-border/60 animate-in fade-in-50 duration-200">
            <span className="text-xs font-medium text-foreground flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-accent" />
              Safe for viewers up to:
            </span>
            <Select value={spoilerThreshold} onValueChange={(val) => val && setSpoilerThreshold(val)}>
              <SelectTrigger className="h-7 text-xs bg-secondary/80 border-border/70 rounded-lg">
                <SelectValue placeholder="Select episode threshold" />
              </SelectTrigger>
              <SelectContent align="end" className="bg-card border-border/80 shadow-xl rounded-xl z-50">
                {SPOILER_SAFE_OPTIONS.map((opt) => (
                  <SelectItem key={opt} value={opt} className="text-xs cursor-pointer">
                    {opt}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}
      </div>

      {/* Hidden File Input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        onChange={handleFileChange}
        className="hidden"
      />
    </div>
  );
}
