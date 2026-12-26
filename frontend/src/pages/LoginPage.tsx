import { useState, type FormEvent } from "react";
import { Link, useLocation } from "wouter";
import { useQueryClient } from "@tanstack/react-query";
import {
  useLogin,
  getGetCurrentUserQueryKey,
  getListHistoryQueryKey,
} from "@workspace/api-client-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Seo } from "@/components/seo/Seo";
import { toast } from "sonner";
import { AlertCircle } from "lucide-react";
import { errorText } from "@/lib/remix/api";
import { nextPage } from "@/lib/utils/next-page";
import { AuthShell } from "@/components/layout/AuthShell";

export default function LoginPage() {
  const [, navigate] = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const login = useLogin();
  const queryClient = useQueryClient();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await login.mutateAsync({ email, password });
      await queryClient.invalidateQueries({ queryKey: getGetCurrentUserQueryKey() });
      await queryClient.refetchQueries({ queryKey: getGetCurrentUserQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getListHistoryQueryKey() });
      toast.success("Welcome back.");
      navigate(nextPage());
    } catch (e) {
      setErr(errorText(e));
    }
  };

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to keep your download history and unlock higher limits."
    >
      <Seo title="Sign in — VideoSave" description="Sign in to your VideoSave account." />
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 h-11"
            placeholder="you@example.com"
          />
        </div>
        <div>
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 h-11"
            placeholder="••••••••"
          />
        </div>
        {err && (
          <div role="alert" className="flex items-center gap-2 text-sm text-destructive">
            <AlertCircle aria-hidden className="h-4 w-4 shrink-0" />
            {err}
          </div>
        )}
        <Button
          type="submit"
          disabled={login.isPending}
          size="lg"
          className="w-full"
        >
          {login.isPending ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted-foreground">
        Don't have an account?{" "}
        <Link href={`/auth/register${window.location.search}`} className="text-primary font-medium hover:underline">
          Create one
        </Link>
      </p>
    </AuthShell>
  );
}
