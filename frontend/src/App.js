import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { Toaster } from "./components/ui/sonner";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LangProvider, useProfileLanguage } from "./i18n";
import Landing from "./pages/Landing";
import AppShell from "./components/AppShell";
import Playbook from "./pages/Playbook";
import Settings from "./pages/Settings";
import Discover from "./pages/Discover";
import Contacts from "./pages/Contacts";
import Calls from "./pages/Calls";
import Today from "./pages/Today";

const ProtectedRoute = ({ children }) => {
  const { user } = useAuth();
  if (user === undefined)
    return (
      <div data-testid="auth-loading" className="flex min-h-screen items-center justify-center bg-page">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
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
