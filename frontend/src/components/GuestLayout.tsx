import { Link, Outlet } from "react-router";

export default function GuestLayout() {
  return (
    <>
      <header className="flex items-center justify-between border-b border-gray-300 px-4 py-2">
        <span className="text-lg font-semibold">Chat</span>
        <nav className="flex gap-4">
          <Link to="/login">Sign in</Link>
          <Link to="/register">Register</Link>
        </nav>
      </header>
      <Outlet />
    </>
  );
}
