import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, Outlet, useNavigate } from "react-router";
import { client } from "../api/client";
import { dropOtherUsersData } from "../auth/useMe";

export default function AppLayout() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const signOut = useMutation({
    mutationFn: async () => {
      const { error } = await client.POST("/api/v1/auth/logout");
      if (error) throw error;
    },
    onSuccess: () => {
      dropOtherUsersData(queryClient);
      queryClient.setQueryData(["me"], null);
      navigate("/login");
    },
  });

  return (
    <>
      <header className="flex items-center justify-between border-b border-gray-300 px-4 py-2">
        <span className="text-lg font-semibold">Chat</span>
        <nav className="flex items-center gap-4">
          <Link to="/sessions">Sessions</Link>
          <Link to="/change-password">Change password</Link>
          <button type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
            Sign out
          </button>
        </nav>
      </header>
      <Outlet />
    </>
  );
}
