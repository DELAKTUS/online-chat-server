import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

export default function ResetPasswordPage() {
  const { hash } = useLocation();
  const [token] = useState(() => new URLSearchParams(hash.slice(1)).get("token"));
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const navigate = useNavigate();

  const reset = useMutation({
    mutationFn: async () => {
      const { error, response } = await client.POST("/api/v1/auth/password-reset/confirm", {
        body: { token: token ?? "", new_password: password },
      });
      if (response.status === 404) return "invalid";
      if (error) throw error;
      return "done";
    },
    onSuccess: (outcome) => {
      if (outcome === "done") navigate("/login?reset=done");
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const problem =
      password.length < 8
        ? "Password must be at least 8 characters"
        : password !== confirm
          ? "Passwords do not match"
          : null;
    setFormError(problem);
    if (!problem) reset.mutate();
  };

  if (!token || reset.data === "invalid") {
    return (
      <main className="mx-auto mt-16 max-w-sm rounded border border-gray-300 p-6">
        <p className="mb-3 text-red-600">Reset link is invalid or has expired</p>
        <Link to="/forgot-password">Request a new link</Link>
      </main>
    );
  }

  const errorText = formError ?? (reset.isError ? errorMessage(reset.error) : null);

  return (
    <main className="mx-auto mt-16 max-w-sm rounded border border-gray-300 p-6">
      <h1 className="mb-4 text-xl font-semibold">Set a new password</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label htmlFor="password" className="flex flex-col gap-1">
          New password
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
        <label htmlFor="confirm" className="flex flex-col gap-1">
          Confirm new password
          <input
            id="confirm"
            type="password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
        <button
          type="submit"
          disabled={reset.isPending}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Set new password
        </button>
      </form>
      {errorText && <p className="mt-3 text-red-600">{errorText}</p>}
    </main>
  );
}
