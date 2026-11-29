import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { accountDeletion, client } from "../api/client";
import { errorMessage } from "../api/errors";
import ConfirmDialog from "../components/ConfirmDialog";

export default function ProfilePage() {
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");

  const ownedRooms = useQuery({
    queryKey: ["owned-rooms"],
    enabled: deleting,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/users/me/owned-rooms");
      if (error) throw error;
      return data;
    },
  });

  const remove = useMutation({
    mutationFn: async () => {
      accountDeletion.pending = true;
      const { error } = await client.DELETE("/api/v1/users/me", {
        body: { current_password: deletePassword },
      });
      if (error) throw error;
    },
    onError: () => {
      accountDeletion.pending = false;
    },
    onSuccess: () => window.location.assign("/login?account=deleted"),
  });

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
      <h2 className="mt-8 mb-2 font-semibold">Delete account</h2>
      <ConfirmDialog
        open={deleting}
        onOpenChange={(next) => {
          setDeleting(next);
          setDeletePassword("");
          remove.reset();
        }}
        title="Delete your account?"
        action="Delete account"
        onConfirm={() => remove.mutate()}
        pending={remove.isPending || !ownedRooms.isSuccess || ownedRooms.isFetching}
        error={
          remove.isError
            ? errorMessage(remove.error)
            : ownedRooms.isError
              ? "Could not load your rooms. Close and try again."
              : null
        }
        trigger={
          <button type="button" className="rounded border border-red-600 px-3 py-2 text-red-600">
            Delete account
          </button>
        }
      >
        {ownedRooms.data &&
          (ownedRooms.data.length === 0 ? (
            <p className="mb-3">You own no rooms.</p>
          ) : (
            <>
              <p className="mb-1">
                These rooms will be deleted with all their messages, files and images:
              </p>
              <ul className="mb-3">
                {ownedRooms.data.map((room) => (
                  <li key={room.chat_id}>
                    {`#${room.name} — ${room.member_count} ${room.member_count === 1 ? "member" : "members"}`}
                  </li>
                ))}
              </ul>
            </>
          ))}
        <p className="mb-3">
          {
            'You will leave every other room. Your messages there and in personal dialogs stay and show as "deleted user".'
          }
        </p>
        <label htmlFor="delete-current" className="mb-3 flex flex-col gap-1">
          Current password
          <input
            id="delete-current"
            type="password"
            value={deletePassword}
            onChange={(e) => setDeletePassword(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1"
          />
        </label>
      </ConfirmDialog>
    </main>
  );
}
