import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { errorMessage } from "../api/errors";
import { useLogin } from "../auth/useLogin";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [keepSignedIn, setKeepSignedIn] = useState(true);
  const [params] = useSearchParams();
  const login = useLogin();

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    login.mutate({ email, password, keep_signed_in: keepSignedIn });
  };

  return (
    <main className="mx-auto mt-16 max-w-sm rounded border border-gray-300 p-6">
      <h1 className="mb-4 text-xl font-semibold">Sign in</h1>
      {params.get("session") === "ended" && (
        <p className="mb-3">Your session has ended. Sign in again.</p>
      )}
      {params.get("account") === "deleted" && (
        <p className="mb-3">Your account has been deleted.</p>
      )}
      {params.get("registered") === "1" && (
        <p className="mb-3">Account created. Sign in to continue.</p>
      )}
      {params.get("reset") === "done" && (
        <p className="mb-3">Password changed. Sign in with your new password.</p>
      )}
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
        <label htmlFor="keep" className="flex items-center gap-2">
          <input
            id="keep"
            type="checkbox"
            checked={keepSignedIn}
            onChange={(e) => setKeepSignedIn(e.target.checked)}
          />
          Keep me signed in
        </label>
        <button
          type="submit"
          disabled={login.isPending}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Sign in
        </button>
      </form>
      <Link to="/forgot-password" className="mt-3 block">
        Forgot password?
      </Link>
      {login.isError && <p className="mt-3 text-red-600">{errorMessage(login.error)}</p>}
    </main>
  );
}
