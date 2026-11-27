import { Navigate, Outlet, Route, Routes } from "react-router";
import { useMe } from "./auth/useMe";
import AppLayout from "./components/AppLayout";
import GuestLayout from "./components/GuestLayout";
import ChatPage from "./pages/ChatPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import LandingRedirect from "./pages/LandingRedirect";
import LoginPage from "./pages/LoginPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import ProfilePage from "./pages/ProfilePage";
import PublicRoomsPage from "./pages/PublicRoomsPage";
import RegisterPage from "./pages/RegisterPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import SessionsPage from "./pages/SessionsPage";

function GuestOnly() {
  const { data: me, isPending } = useMe();
  if (isPending) return null;
  return me ? <Navigate to="/" replace /> : <Outlet />;
}

function RequireAuth() {
  const { data: me, isPending } = useMe();
  if (isPending) return null;
  return me ? <Outlet /> : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route element={<GuestLayout />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>
      </Route>
      <Route element={<GuestLayout />}>
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/" element={<LandingRedirect />} />
          <Route path="/chats/:chatId" element={<ChatPage />} />
          <Route path="/sessions" element={<SessionsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/public-rooms" element={<PublicRoomsPage />} />
          <Route
            path="/private-rooms"
            element={
              <PlaceholderPage text="Private rooms are listed in the sidebar under ROOMS." />
            }
          />
          <Route path="/contacts" element={<PlaceholderPage text="No contacts yet" />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
