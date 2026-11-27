import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

export default function ProfilePage() {
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const change = useMutation({
    mutationFn: async () => {
      const { error } = await client.POST("/api/v1/users/me/password", {
        body: { current_password: current, new_password: password },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      setCurrent("");
      setPassword("");
      setConfirm("");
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
    if (!problem) change.mutate();
  };

  const errorText = formError ?? (change.isError ? errorMessage(change.error) : null);

  return (
    <main className="max-w-sm p-4">
      <h1 className="mb-4 text-xl font-semibold">Profile</h1>
      <h2 className="mb-2 font-semibold">Change password</h2>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label htmlFor="current" className="flex flex-col gap-1">
          Current password
          <input
            id="current"
            type="password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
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
          disabled={change.isPending}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Change password
        </button>
      </form>
      {errorText && <p className="mt-3 text-red-600">{errorText}</p>}
      {change.isSuccess && !formError && (
        <p className="mt-3">Password changed. Your other sessions stay signed in.</p>
      )}
    </main>
  );
}
