"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { useToast } from "@/components/providers/toast-provider";

function fallbackCopy(value: string): boolean {
  const textarea = document.createElement("textarea");
  textarea.value = value;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand("copy");
  textarea.remove();
  return copied;
}

export function HashValue({
  label,
  value,
  fallback = "Not provided",
}: {
  label: string;
  value?: string | null;
  fallback?: string;
}) {
  const { toast } = useToast();
  const [copied, setCopied] = useState(false);

  async function copy() {
    if (!value) return;
    try {
      let copiedSuccessfully = false;
      if (navigator.clipboard?.writeText) {
        try {
          await navigator.clipboard.writeText(value);
          copiedSuccessfully = true;
        } catch {
          copiedSuccessfully = fallbackCopy(value);
        }
      } else {
        copiedSuccessfully = fallbackCopy(value);
      }
      if (!copiedSuccessfully) throw new Error("Clipboard unavailable");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
      toast(`${label} copied`, "success");
    } catch {
      toast(`Unable to copy ${label.toLowerCase()}`, "error");
    }
  }

  return (
    <div>
      <dt className="text-xs font-medium uppercase text-muted-foreground">
        {label}
      </dt>
      <dd className="mt-1 flex items-start gap-2">
        <span
          className="min-w-0 flex-1 break-all font-mono text-xs"
          title={value ?? undefined}
        >
          {value || fallback}
        </span>
        {value && (
          <button
            type="button"
            onClick={copy}
            className="shrink-0 rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
            aria-label={`Copy ${label.toLowerCase()}`}
          >
            {copied ? <Check size={15} /> : <Copy size={15} />}
          </button>
        )}
      </dd>
    </div>
  );
}
