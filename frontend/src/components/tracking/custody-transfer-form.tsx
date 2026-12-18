"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useToast } from "@/components/providers/toast-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api/client";
import type { CustodyEvent } from "@/types/api";

const schema = z.object({
  action: z.enum(["MANUFACTURED", "SHIPPED", "RECEIVED"]),
  to_party_id: z.string().min(1, "Recipient user ID is required"),
  location: z.string().optional(),
  notes: z.string().optional(),
});

type FormValues = z.infer<typeof schema>;

export function CustodyTransferForm({ productId }: { productId: string }) {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [serverError, setServerError] = useState("");
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { action: "SHIPPED" },
  });

  async function submit(values: FormValues) {
    setServerError("");
    try {
      await apiFetch<CustodyEvent>("custody/transfer", {
        method: "POST",
        body: JSON.stringify({ product_id: productId, ...values }),
      });
      toast("Custody event recorded", "success");
      reset();
      await queryClient.invalidateQueries({ queryKey: ["custody", productId] });
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Custody transfer failed";
      setServerError(message);
      toast(message, "error");
    }
  }

  return (
    <form onSubmit={handleSubmit(submit)} className="space-y-4">
      {serverError && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {serverError}
        </p>
      )}
      <div>
        <label htmlFor="action" className="mb-1.5 block text-sm font-medium">
          Custody action
        </label>
        <select
          id="action"
          className="h-11 w-full rounded-lg border border-border bg-background px-3 text-sm"
          aria-invalid={Boolean(errors.action)}
          aria-describedby={errors.action ? "action-error" : undefined}
          {...register("action")}
        >
          <option value="MANUFACTURED">Manufactured</option>
          <option value="SHIPPED">Shipped</option>
          <option value="RECEIVED">Received</option>
        </select>
        {errors.action && (
          <p id="action-error" className="mt-1 text-xs text-red-600">
            {errors.action.message}
          </p>
        )}
      </div>
      <div>
        <label
          htmlFor="to_party_id"
          className="mb-1.5 block text-sm font-medium"
        >
          Recipient user ID
        </label>
        <Input
          id="to_party_id"
          aria-invalid={Boolean(errors.to_party_id)}
          aria-describedby={
            errors.to_party_id ? "to-party-id-error" : undefined
          }
          {...register("to_party_id")}
        />
        {errors.to_party_id && (
          <p id="to-party-id-error" className="mt-1 text-xs text-red-600">
            {errors.to_party_id.message}
          </p>
        )}
      </div>
      <div>
        <label htmlFor="location" className="mb-1.5 block text-sm font-medium">
          Location
        </label>
        <Input id="location" {...register("location")} />
      </div>
      <div>
        <label htmlFor="notes" className="mb-1.5 block text-sm font-medium">
          Notes
        </label>
        <textarea
          id="notes"
          rows={3}
          className="w-full rounded-lg border border-border bg-background p-3 text-sm"
          {...register("notes")}
        />
      </div>
      <Button type="submit" disabled={isSubmitting} className="w-full">
        {isSubmitting ? "Recording..." : "Record custody event"}
      </Button>
    </form>
  );
}
