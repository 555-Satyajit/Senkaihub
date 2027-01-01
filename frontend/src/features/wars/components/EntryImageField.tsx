import { ImageUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PostImageAttachment } from "@/features/create-post";
import type { PostUploadState } from "@/features/media";

interface EntryImageFieldProps {
  image: { file: File; previewUrl: string } | null;
  upload: PostUploadState;
  disabled: boolean;
  onChoose: () => void;
  onRemove: () => void;
  onRetry: () => void;
}

const fileSize = (bytes: number) => `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

export function EntryImageField({
  image,
  upload,
  disabled,
  onChoose,
  onRemove,
  onRetry,
}: EntryImageFieldProps) {
  if (!image) {
    return (
      <Button
        type="button"
        variant="outline"
        onClick={onChoose}
        className="h-32 w-full flex-col gap-2 border-dashed whitespace-normal"
      >
        <ImageUp aria-hidden="true" className="size-6" />
        Choose your drawing
        <span className="text-xs text-muted-foreground">JPEG, PNG or WebP, up to 10 MB</span>
      </Button>
    );
  }
  return (
    <PostImageAttachment
      previewUrl={image.previewUrl}
      fileName={image.file.name}
      fileSize={fileSize(image.file.size)}
      upload={upload}
      spoilerFor={null}
      disabled={disabled}
      onOpenPreview={() => window.open(image.previewUrl, "_blank", "noopener")}
      onReplace={onChoose}
      onRemove={onRemove}
      onRetry={onRetry}
    />
  );
}
