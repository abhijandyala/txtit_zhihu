import { useState } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { Toaster } from "./components/ui/sonner";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LangProvider, useProfileLanguage, useT } from "./i18n";
import Landing from "./pages/Landing";
import AppShell from "./components/AppShell";
import Playbook from "./pages/Playbook";
import Settings from "./pages/Settings";
import Discover from "./pages/Discover";
import Contacts from "./pages/Contacts";
import Calls from "./pages/Calls";
import Today from "./pages/Today";

// The backend can't be reached: say so (with a retry) instead of looking signed out.
function ServerDown() {
  const { checkAuth } = useAuth();
  const { t } = useT();
  const [busy, setBusy] = useState(false);
  return (
    <div className="flex min-h-screen items-center justify-center bg-white p-5" data-testid="server-down">
      <div className="w-full max-w-md rounded-panel border border-hairline p-6 text-center sm:p-8">
        <p className="text-2xl font-medium tracking-[-0.02em] text-ink">{t("common.serverDown")}</p>
        <p className="mt-2 text-[15px] leading-relaxed text-body">{t("common.serverDownHint")}</p>
        <button onClick={async () => { setBusy(true); await checkAuth(); setBusy(false); }} disabled={busy}
          className="mt-6 inline-flex h-10 min-w-[96px] items-center justify-center rounded-lg bg-ink px-4 text-sm text-white transition-colors hover:bg-slate-800 disabled:opacity-50" data-testid="server-retry">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : t("common.retry")}
        </button>
      </div>
    </div>
  );
}

const ProtectedRoute = ({ children }) => {
  const { user, serverDown } = useAuth();
  if (serverDown) return <ServerDown />;
  if (user === undefined)
    return (
      <div data-testid="auth-loading" className="flex min-h-screen items-center justify-center bg-white">
        <Loader2 className="h-5 w-5 animate-spin text-body" strokeWidth={1.75} />
      </div>
    );
  if (!user) return <Navigate to="/" replace />;
  return children;
};

function AppRouter() {
  const { user } = useAuth();
  useProfileLanguage(user);
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/today" element={<Today />} />
        <Route path="/playbook" element={<Playbook />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/discover" element={<Discover />} />
        <Route path="/contacts" element={<Contacts />} />
        <Route path="/calls" element={<Calls />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LangProvider>
        <AuthProvider>
          <AppRouter />
          <Toaster position="top-center" richColors />
        </AuthProvider>
      </LangProvider>
    </BrowserRouter>
  );
}
