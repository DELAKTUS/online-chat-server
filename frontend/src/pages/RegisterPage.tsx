import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { client } from "../api/client";

export default function RegisterPage() {
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");

  const register = useMutation({
    mutationFn: async () => {
      const { data, error } = await client.POST("/api/v1/auth/register", {
        body: { email, username, password },
      });
      if (error) throw error;
      return data;
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    register.mutate();
  };

  const failure = register.error as { detail?: unknown } | null;
  const failureText =
    typeof failure?.detail === "string" ? failure.detail : "Registration failed. Try again.";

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
            onChange={(e) => setUsername(e.target.value)}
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
        <button type="submit" className="rounded bg-blue-600 px-3 py-2 text-white">
          Create account
        </button>
      </form>
      {register.isSuccess && <p className="mt-3">Account created for {register.data.username}.</p>}
      {register.isError && <p className="mt-3 text-red-600">{failureText}</p>}
    </main>
  );
}
