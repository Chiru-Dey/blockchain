"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useToast } from "@/components/providers/toast-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  parseApiErrorResponse,
  toApiError,
} from "@/lib/api/error-parser";

const schema = z.object({
  username: z
    .string()
    .min(3)
    .max(50)
    .regex(/^[a-zA-Z0-9_.-]+$/, "Use letters, numbers, dots, underscores or dashes"),
  password: z.string().min(8).max(128),
  role: z.enum(["manufacturer", "distributor", "retailer"]),
});

type FormValues = z.infer<typeof schema>;

export function RegisterForm() {
  const router = useRouter();
  const { toast } = useToast();
  const [serverError, setServerError] = useState("");
  const [requestPending, setRequestPending] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { role: "manufacturer" },
  });

  async function submit(values: FormValues) {
    if (requestPending) return;
    setRequestPending(true);
    setServerError("");
    try {
      const response = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(values),
      });
      if (!response.ok) {
        const error = await parseApiErrorResponse(
          response,
          "Unable to create an account. Please try again.",
        );
        setServerError(error.message);
        toast(error.message, "error");
        return;
      }
      await response.json();
      toast("Account created. Please sign in.", "success");
      router.replace("/login");
    } catch (error) {
      const apiError = toApiError(
        error,
        "Unable to create an account. Please try again.",
      );
      setServerError(apiError.message);
      toast(apiError.message, "error");
    } finally {
      setRequestPending(false);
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
        <label htmlFor="username" className="mb-1.5 block text-sm font-medium">
          Username
        </label>
        <Input
          id="username"
          autoComplete="username"
          aria-invalid={Boolean(errors.username)}
          aria-describedby={errors.username ? "username-error" : undefined}
          {...register("username")}
        />
        {errors.username && (
          <p id="username-error" className="mt-1 text-xs text-red-600">
            {errors.username.message}
          </p>
        )}
      </div>
      <div>
        <label htmlFor="password" className="mb-1.5 block text-sm font-medium">
          Password
        </label>
        <Input
          id="password"
          type="password"
          autoComplete="new-password"
          aria-invalid={Boolean(errors.password)}
          aria-describedby={errors.password ? "password-error" : undefined}
          {...register("password")}
        />
        {errors.password && (
          <p id="password-error" className="mt-1 text-xs text-red-600">
            {errors.password.message}
          </p>
        )}
      </div>
      <div>
        <label htmlFor="role" className="mb-1.5 block text-sm font-medium">
          Account role
        </label>
        <select
          id="role"
          className="h-11 w-full rounded-lg border border-border bg-background px-3 text-sm"
          aria-invalid={Boolean(errors.role)}
          aria-describedby={errors.role ? "role-error" : undefined}
          {...register("role")}
        >
          <option value="manufacturer">Manufacturer</option>
          <option value="distributor">Distributor</option>
          <option value="retailer">Retailer</option>
        </select>
        {errors.role && (
          <p id="role-error" className="mt-1 text-xs text-red-600">
            {errors.role.message}
          </p>
        )}
      </div>
      <Button
        type="submit"
        disabled={isSubmitting || requestPending}
        className="w-full"
      >
        {isSubmitting ? "Creating account..." : "Create account"}
      </Button>
    </form>
  );
}
