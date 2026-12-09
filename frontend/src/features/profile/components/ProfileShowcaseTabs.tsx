"use client";

import { useState } from "react";
import { 
  Image as ImageIcon, 
  Trophy, 
  Flame, 
  Shield, 
  Swords, 
  Crown, 
  Star, 
  Zap, 
  Target, 
  Lock,
  Award
} from "lucide-react";
import { ClanAchievement } from "../model/profile-types";
import { PostItem } from "@/features/feed/model/feed-types";
import { ProfilePostGridItem } from "./ProfilePostGridItem";
import { PostDetailModal } from "./PostDetailModal";
import { ProfileFeedView } from "./ProfileFeedView";
import { ProfileEmptyState } from "./ProfileEmptyState";

interface ProfileShowcaseTabsProps {
  posts: PostItem[];
  achievements: ClanAchievement[];
  username: string;
}

export function ProfileShowcaseTabs({ 
  posts, 
  achievements,
  username,
}: ProfileShowcaseTabsProps) {
  const [activeTab, setActiveTab] = useState<"posts" | "clan_wars" | "achievements">("posts");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [selectedPost, setSelectedPost] = useState<PostItem | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [mobileFeedActivePostId, setMobileFeedActivePostId] = useState<string | null>(null);

  const handleSelectPost = (post: PostItem) => {
    // If mobile viewport (< 768px): Open Instagram full scrolling feed view starting at clicked post
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      setMobileFeedActivePostId(post.id);
    } else {
      // Desktop: Open 2-pane lightbox dialog
      setSelectedPost(post);
      setIsModalOpen(true);
    }
  };

  const clanWarPosts = posts.filter((p) => p.category === "Clan War Entry" || p.category === "Fan Art");

  const filteredPosts = posts.filter((p) => {
    if (categoryFilter === "all") return true;
    if (categoryFilter === "Polls") return Boolean(p.poll);
    return p.category.toLowerCase().includes(categoryFilter.toLowerCase());
  });

  const renderIcon = (type: ClanAchievement["iconType"]) => {
    switch (type) {
      case "trophy":
        return <Trophy className="w-8 h-8 stroke-[2.2]" />;
      case "flame":
        return <Flame className="w-8 h-8 stroke-[2.2]" />;
      case "shield":
        return <Shield className="w-8 h-8 stroke-[2.2]" />;
      case "swords":
        return <Swords className="w-8 h-8 stroke-[2.2]" />;
      case "crown":
        return <Crown className="w-8 h-8 stroke-[2.2]" />;
      case "star":
        return <Star className="w-8 h-8 stroke-[2.2]" />;
      case "zap":
        return <Zap className="w-8 h-8 stroke-[2.2]" />;
      case "target":
        return <Target className="w-8 h-8 stroke-[2.2]" />;
      default:
        return <Award className="w-8 h-8 stroke-[2.2]" />;
    }
  };

  // If mobile feed view is active, render full Instagram feed stream with back-to-grid capability
  if (mobileFeedActivePostId) {
    const activeStreamPosts = activeTab === "clan_wars" ? clanWarPosts : filteredPosts;
    return (
      <ProfileFeedView
        posts={activeStreamPosts}
        initialPostId={mobileFeedActivePostId}
        onBackToGrid={() => setMobileFeedActivePostId(null)}
        username={username}
      />
    );
  }

  return (
    <div className="w-full flex flex-col gap-6">
      {/* Instagram-style Single Row Tab Navigation */}
      <div role="tablist" aria-label="Profile showcase tabs" className="flex items-center border-t border-b border-border/40 w-full">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "posts"}
          onClick={() => setActiveTab("posts")}
          aria-label="Posts"
          className={`flex items-center justify-center gap-2 py-3.5 sm:py-3 transition-all relative cursor-pointer select-none flex-1 ${
            activeTab === "posts"
              ? "text-primary border-b-2 border-primary -mb-px font-bold"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          <ImageIcon className="w-5 h-5 sm:w-4 sm:h-4 shrink-0" />
          <span className="hidden sm:inline text-xs sm:text-[13px] font-bold tracking-wider uppercase">
            Posts ({posts.length})
          </span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "clan_wars"}
          onClick={() => setActiveTab("clan_wars")}
          aria-label="Clan Wars"
          className={`flex items-center justify-center gap-2 py-3.5 sm:py-3 transition-all relative cursor-pointer select-none flex-1 ${
            activeTab === "clan_wars"
              ? "text-primary border-b-2 border-primary -mb-px font-bold"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          <Swords className="w-5 h-5 sm:w-4 sm:h-4 shrink-0" />
          <span className="hidden sm:inline text-xs sm:text-[13px] font-bold tracking-wider uppercase">
            Clan Wars ({clanWarPosts.length})
          </span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "achievements"}
          onClick={() => setActiveTab("achievements")}
          aria-label="Achievements"
          className={`flex items-center justify-center gap-2 py-3.5 sm:py-3 transition-all relative cursor-pointer select-none flex-1 ${
            activeTab === "achievements"
              ? "text-primary border-b-2 border-primary -mb-px font-bold"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          <Trophy className="w-5 h-5 sm:w-4 sm:h-4 shrink-0" />
          <span className="hidden sm:inline text-xs sm:text-[13px] font-bold tracking-wider uppercase">
            Achievements ({achievements.length})
          </span>
        </button>
      </div>

      {/* 1. Posts Tab Content - Instagram 3-column Grid on Mobile, 4-column on Desktop */}
      {activeTab === "posts" && (
        <div className="flex flex-col gap-3 sm:gap-4">
          {/* Quick Sub-filters */}
          <div className="flex items-center gap-1.5 sm:gap-2 overflow-x-auto no-scrollbar py-1">
            {["all", "Fan Art", "Discussion", "Cosplay", "Polls"].map((filterKey) => (
              <button
                key={filterKey}
                type="button"
                aria-pressed={categoryFilter === filterKey}
                onClick={() => setCategoryFilter(filterKey)}
                className={`px-3 py-1 rounded-full text-xs font-semibold border transition-all cursor-pointer shrink-0 ${
                  categoryFilter === filterKey
                    ? "bg-primary text-primary-foreground border-primary shadow-sm"
                    : "bg-secondary/70 text-muted-foreground hover:text-foreground border-border/60"
                }`}
              >
                {filterKey === "all" ? "All Posts" : filterKey}
              </button>
            ))}
          </div>

          {filteredPosts.length === 0 ? (
            <ProfileEmptyState
              icon={ImageIcon}
              title="No posts yet"
              description="Posts shared from this profile will show up here."
            />
          ) : (
            <div className="grid grid-cols-3 sm:grid-cols-3 lg:grid-cols-4 gap-1 sm:gap-4 md:gap-5">
              {filteredPosts.map((post) => (
                <ProfilePostGridItem
                  key={post.id}
                  post={post}
                  onSelectPost={handleSelectPost}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {/* 2. Clan Wars Tab Content */}
      {activeTab === "clan_wars" && clanWarPosts.length === 0 && (
        <ProfileEmptyState
          icon={Swords}
          title="No clan war entries yet"
          description="Entries submitted to clan wars will show up here."
        />
      )}
      {activeTab === "clan_wars" && clanWarPosts.length > 0 && (
        <div className="grid grid-cols-3 sm:grid-cols-3 lg:grid-cols-4 gap-1 sm:gap-4 md:gap-5">
          {clanWarPosts.map((post) => (
            <ProfilePostGridItem 
              key={post.id} 
              post={post} 
              onSelectPost={handleSelectPost}
            />
          ))}
        </div>
      )}

      {/* 3. Instagram Desktop Lightbox Modal */}
      <PostDetailModal
        post={selectedPost}
        open={isModalOpen}
        onOpenChange={setIsModalOpen}
      />

      {/* 2. Reddit / Trailhead Style Circular Collectible Badges Grid */}
      {activeTab === "achievements" && achievements.length === 0 && (
        <ProfileEmptyState
          icon={Trophy}
          title="No achievements yet"
          description="Badges earned in clan wars and events will show up here."
        />
      )}
      {activeTab === "achievements" && achievements.length > 0 && (
        <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 gap-y-7 gap-x-4 py-3">
          {achievements.map((ach) => {
            const isLocked = ach.isLocked;

            // Palette definitions mirroring Reddit/Trailhead 3D golden bevel tokens
            let rimGradient = "from-[#FFB703] via-[#FB8500] to-[#E85D04]"; // Reddit warm golden rim
            let innerCore = "bg-gradient-to-b from-[#1C1635] via-[#241E45] to-[#120F26] text-amber-300";
            let iconColor = "text-amber-300 drop-shadow-[0_2px_8px_rgba(251,133,0,0.6)]";
            let glow = "group-hover:shadow-[0_0_28px_rgba(251,133,0,0.45)]";

            if (ach.tier === "Crimson" && !isLocked) {
              rimGradient = "from-[#FF4D4D] via-[#D90429] to-[#800F2F]";
              innerCore = "bg-gradient-to-b from-[#2B0E17] via-[#380E1C] to-[#16060B] text-rose-300";
              iconColor = "text-rose-400 drop-shadow-[0_2px_8px_rgba(217,4,41,0.7)]";
              glow = "group-hover:shadow-[0_0_28px_rgba(217,4,41,0.5)]";
            } else if (ach.tier === "Diamond" && !isLocked) {
              rimGradient = "from-[#70E000] via-[#38B000] to-[#007200]";
              innerCore = "bg-gradient-to-b from-[#0D2818] via-[#0F3822] to-[#05160E] text-emerald-300";
              iconColor = "text-emerald-300 drop-shadow-[0_2px_8px_rgba(56,176,0,0.6)]";
              glow = "group-hover:shadow-[0_0_28px_rgba(56,176,0,0.5)]";
            }

            if (isLocked) {
              rimGradient = "from-[#3A3D4A] via-[#2A2C35] to-[#1E2027]";
              innerCore = "bg-[#181920] text-muted-foreground/40";
              iconColor = "text-muted-foreground/40";
              glow = "group-hover:shadow-none";
            }

            return (
              <div
                key={ach.id}
                className="group flex flex-col items-center text-center cursor-pointer select-none transition-transform duration-200 hover:-translate-y-1.5"
                title={`${ach.title} - ${ach.description}`}
              >
                {/* 3D Beveled Reddit-Style Medallion */}
                <div
                  className={`relative w-20 h-20 sm:w-22 sm:h-22 rounded-full p-[3px] bg-gradient-to-b ${rimGradient} shadow-[0_6px_16px_rgba(0,0,0,0.5)] ${glow} transition-all duration-300 flex items-center justify-center`}
                >
                  {/* Subtle Top Specular Sheen (Reddit Badge shine effect) */}
                  <div className="absolute inset-x-2 top-1 h-[38%] rounded-t-full bg-gradient-to-b from-white/35 to-transparent pointer-events-none opacity-80" />

                  {/* Inner Coin Core Surface */}
                  <div
                    className={`w-full h-full rounded-full ${innerCore} flex items-center justify-center relative overflow-hidden border border-black/30 shadow-inner`}
                  >
                    {/* Starfield / Sparkle background pattern inside coin */}
                    <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_40%,rgba(255,255,255,0.12)_0%,transparent_70%)]" />

                    {/* Medal Character Icon or Lock */}
                    <div className={`relative z-10 transition-transform duration-200 group-hover:scale-110 ${iconColor}`}>
                      {isLocked ? (
                        <Lock className="w-7 h-7 stroke-[2]" />
                      ) : (
                        renderIcon(ach.iconType)
                      )}
                    </div>
                  </div>
                </div>

                {/* Badge Title */}
                <h4
                  className={`font-heading font-semibold text-[11px] sm:text-xs mt-2.5 max-w-[105px] truncate transition-colors ${
                    isLocked ? "text-muted-foreground/70" : "text-foreground group-hover:text-primary"
                  }`}
                >
                  {ach.title}
                </h4>

                {/* Date or Locked Progress Subtitle (like Reddit streaks/dates) */}
                <span className="text-[10px] text-muted-foreground/70 mt-0.5 font-medium">
                  {isLocked ? ach.progress || "Locked" : ach.unlockedAt}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
