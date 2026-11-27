import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");

  const request = useMutation({
    mutationFn: async () => {
      const { data, error } = await client.POST("/api/v1/auth/password-reset/request", {
        body: { email },
      });
      if (error) throw error;
      return data;
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    request.mutate();
  };

  return (
    <main className="mx-auto mt-16 max-w-sm rounded border border-gray-300 p-6">
      <h1 className="mb-4 text-xl font-semibold">Forgot password</h1>
      {request.isSuccess ? (
        <>
          <p>If an account with that email exists, a reset link has been sent.</p>
          {typeof request.data.inbox_url === "string" && (
            <a href={request.data.inbox_url} className="mt-3 block">
              Open the mail inbox
            </a>
          )}
        </>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-3">
          <label htmlFor="email" className="flex flex-col gap-1">
            Enter your email to reset password
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded border border-gray-300 px-2 py-1"
            />
          </label>
          <button
            type="submit"
            disabled={request.isPending}
            className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
          >
            Send reset link
          </button>
        </form>
      )}
      {request.isError && <p className="mt-3 text-red-600">{errorMessage(request.error)}</p>}
    </main>
  );
}
