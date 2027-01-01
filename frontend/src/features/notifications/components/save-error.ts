import { toast } from "@/components/ui/toast";

export const showSaveError = () =>
  toast.add({ type: "error", title: "We couldn't save that. Try again." });
