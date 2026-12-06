import { NavLink, Outlet } from "react-router-dom";
import { Compass, LogOut, Network, PhoneCall, Settings, Sun, Users } from "lucide-react";
import { Logo } from "./Logo";
import { useAuth } from "../context/AuthContext";
import { useT } from "../i18n";
import Tour from "./Tour";

export const NAV = [
  { to: "/today", key: "today", icon: Sun },
  { to: "/playbook", key: "playbook", icon: Network },
  { to: "/discover", key: "discover", icon: Compass },
  { to: "/contacts", key: "contacts", icon: Users },
  { to: "/calls", key: "calls", icon: PhoneCall },
  { to: "/settings", key: "settings", icon: Settings },
];

export default function AppShell() {
  const { user, logout } = useAuth();
  const { t, lang, setLang } = useT();

  return (
    <div className="flex min-h-screen bg-page">
      <aside className="flex w-56 shrink-0 flex-col border-r border-slate-200 bg-white" data-testid="sidebar">
        <div className="px-4 py-4">
          <Logo />
        </div>
        <nav className="flex-1 space-y-0.5 px-2">
          {NAV.map(({ to, key, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              data-testid={`nav-${key}`}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span className="font-medium">{t(`nav.${key}`)}</span>
            </NavLink>
          ))}
        </nav>
        <div className="px-3 pb-3">
          <div className="flex rounded-lg bg-slate-100 p-0.5 text-xs" role="group" aria-label={t("common.language")} data-testid="lang-switch">
            {[
              ["en", "EN"],
              ["zh", "中文"],
            ].map(([k, label]) => (
              <button
                key={k}
                onClick={() => setLang(k)}
                data-testid={`lang-${k}`}
                className={`flex-1 rounded-md py-1 font-medium ${lang === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="border-t border-slate-200 p-3">
          <p className="truncate text-sm font-medium text-slate-900">{user?.name || user?.email}</p>
          <p className="truncate text-xs text-slate-500">{user?.is_demo ? t("common.demoAccount") : user?.email}</p>
          <button
            onClick={logout}
            data-testid="sign-out"
            className="mt-2 flex items-center gap-2 text-xs text-slate-500 hover:text-slate-900"
          >
            <LogOut className="h-3.5 w-3.5" /> {t("common.signOut")}
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1">
        <Outlet />
      </main>
      <Tour />
    </div>
  );
}
