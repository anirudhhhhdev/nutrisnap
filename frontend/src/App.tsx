import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import PublicLayout from "./components/PublicLayout";
import Shell from "./components/Shell";
import WakeNotice from "./components/WakeNotice";
import { useAuth } from "./lib/auth";
import Auth from "./pages/Auth";
import Landing from "./pages/Landing";
import Privacy from "./pages/Privacy";
import Diary from "./pages/Diary";
import ModelInfo from "./pages/ModelInfo";
import Profile from "./pages/Profile";
import Snap from "./pages/Snap";
import Trends from "./pages/Trends";

const Boot = () => <div className="boot"><span className="spinner" role="img" aria-label="Loading" /></div>;

function Protected({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const { pathname } = useLocation();
  if (loading) return <Boot />;
  if (!user && pathname === "/") return <Landing />;
  if (!user && pathname === "/model") return <PublicLayout><ModelInfo /></PublicLayout>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <Boot />;
  if (user) return <Navigate to={user.has_profile ? "/" : "/profile"} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <>
    <WakeNotice />
    <Routes>
      <Route path="/privacy" element={<Privacy />} />
      <Route path="/login" element={<PublicOnly><Auth mode="login" /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><Auth mode="register" /></PublicOnly>} />
      <Route element={<Protected><Shell /></Protected>}>
        <Route index element={<Snap />} />
        <Route path="diary" element={<Diary />} />
        <Route path="trends" element={<Trends />} />
        <Route path="profile" element={<Profile />} />
        <Route path="model" element={<ModelInfo />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  );
}
