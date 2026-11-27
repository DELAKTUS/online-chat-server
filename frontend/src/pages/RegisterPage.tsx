import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import { useLogin } from "../auth/useLogin";

export default function RegisterPage() {
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const navigate = useNavigate();
  const login = useLogin();
  const register = useMutation({
    mutationFn: async () => {
      const { error } = await client.POST("/api/v1/auth/register", {
        body: { email, username, password },
      });
      if (error) throw error;
    },
    onSuccess: () =>
      login.mutate(
        { email, password, keep_signed_in: true },
        { onError: () => navigate("/login?registered=1") },
      ),
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const problem = !/^[a-z0-9._-]{3,32}$/.test(username)
      ? "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen"
      : password.length < 8
        ? "Password must be at least 8 characters"
        : password !== confirm
          ? "Passwords do not match"
          : null;
    setFormError(problem);
    if (!problem) register.mutate();
  };

  const errorText = formError ?? (register.isError ? errorMessage(register.error) : null);

  return (
    <main className="mx-auto mt-16 max-w-sm rounded border border-gray-300 p-6">
      <h1 className="mb-4 text-xl font-semibold">Register</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label htmlFor="email" className="flex flex-col gap-1">
          Email
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
        <label htmlFor="username" className="flex flex-col gap-1">
          Username
          <input
            id="username"
            value={username}
            onChange={(e) => setUsername(e.target.value.toLowerCase())}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
        <label htmlFor="password" className="flex flex-col gap-1">
          Password
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
        <label htmlFor="confirm" className="flex flex-col gap-1">
          Confirm password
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
          disabled={register.isPending || login.isPending}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Create account
        </button>
      </form>
      {errorText && <p className="mt-3 text-red-600">{errorText}</p>}
    </main>
  );
}
