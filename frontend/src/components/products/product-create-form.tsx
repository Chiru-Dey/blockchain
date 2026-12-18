"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useToast } from "@/components/providers/toast-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api/client";
import type { Product } from "@/types/api";

const schema = z.object({
  name: z.string().min(1).max(200),
  brand: z.string().min(1).max(100),
  attributes: z.string().refine((value) => {
    try {
      const parsed = JSON.parse(value) as unknown;
      return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed);
    } catch {
      return false;
    }
  }, "Attributes must be a valid JSON object"),
});

type FormValues = z.infer<typeof schema>;

export function ProductCreateForm() {
  const router = useRouter();
  const { toast } = useToast();
  const [serverError, setServerError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { attributes: "{}" },
  });

  async function submit(values: FormValues) {
    setServerError("");
    try {
      const product = await apiFetch<Product>("products", {
        method: "POST",
        body: JSON.stringify({
          name: values.name,
          brand: values.brand,
          attributes: JSON.parse(values.attributes),
        }),
      });
      toast("Product registered", "success");
      router.push(`/products/${product.id}`);
      router.refresh();
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Product registration failed";
      setServerError(message);
      toast(message, "error");
    }
  }

  return (
    <form onSubmit={handleSubmit(submit)} className="space-y-5">
      {serverError && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {serverError}
        </p>
      )}
      <div>
        <label htmlFor="name" className="mb-1.5 block text-sm font-medium">
          Product name
        </label>
        <Input
          id="name"
          aria-invalid={Boolean(errors.name)}
          aria-describedby={errors.name ? "name-error" : undefined}
          {...register("name")}
        />
        {errors.name && (
          <p id="name-error" className="mt-1 text-xs text-red-600">
            {errors.name.message}
          </p>
        )}
      </div>
      <div>
        <label htmlFor="brand" className="mb-1.5 block text-sm font-medium">
          Brand
        </label>
        <Input
          id="brand"
          aria-invalid={Boolean(errors.brand)}
          aria-describedby={errors.brand ? "brand-error" : undefined}
          {...register("brand")}
        />
        {errors.brand && (
          <p id="brand-error" className="mt-1 text-xs text-red-600">
            {errors.brand.message}
          </p>
        )}
      </div>
      <div>
        <label
          htmlFor="attributes"
          className="mb-1.5 block text-sm font-medium"
        >
          Attributes JSON
        </label>
        <textarea
          id="attributes"
          rows={7}
          className="w-full rounded-lg border border-border bg-background p-3 font-mono text-sm"
          aria-invalid={Boolean(errors.attributes)}
          aria-describedby={
            errors.attributes ? "attributes-error" : undefined
          }
          {...register("attributes")}
        />
        {errors.attributes && (
          <p id="attributes-error" className="mt-1 text-xs text-red-600">
            {errors.attributes.message}
          </p>
        )}
      </div>
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Registering..." : "Register product"}
      </Button>
    </form>
  );
}
