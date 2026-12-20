import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiBlob, apiGet, apiPatch, apiUpload, errorMessage } from "./api";
import type { CampaignDetail, Campaign, Me, Product } from "./types";

export const useMe = () => useQuery({ queryKey: ["me"], queryFn: () => apiGet<Me>("/me") });
export const useProducts = () => useQuery({ queryKey: ["products"], queryFn: () => apiGet<Product[]>("/products") });
export const useCampaigns = () => useQuery({ queryKey: ["campaigns"], queryFn: () => apiGet<Campaign[]>("/campaigns") });
export const useCampaign = (id: string | undefined) =>
  useQuery({
    queryKey: ["campaign", id],
    queryFn: () => apiGet<CampaignDetail>(`/campaigns/${id}`),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data?.status === "generating" ? 2000 : false),
  });

export function useUploadProducts(onDone?: (p: Product[]) => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (files: File[]) => {
      const fd = new FormData();
      files.forEach((f) => fd.append("images", f));
      return apiUpload<Product[]>("/products", fd);
    },
    onSuccess: (p) => {
      qc.invalidateQueries({ queryKey: ["products"] });
      toast.success(`${p.length} product${p.length > 1 ? "s" : ""} added — background removed locally`);
      onDone?.(p);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
}

export function useConsent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ai_consent: boolean) => apiPatch<Me>("/me", { ai_consent }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }),
  });
}

export async function downloadFile(path: string, filename: string) {
  try {
    const blob = await apiBlob(path);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  } catch (e) {
    toast.error(errorMessage(e));
  }
}

export const newRequestId = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()));
