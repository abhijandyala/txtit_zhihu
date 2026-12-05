import { NavLink, Outlet } from "react-router-dom";
import { Compass, LogOut, Network, PhoneCall, Settings, Users } from "lucide-react";
import { Logo } from "./Logo";
import { useAuth } from "../context/AuthContext";

export const NAV = [
  { to: "/playbook", label: "Playbook", zh: "经验库", icon: Network },
  { to: "/discover", label: "Discover", zh: "发现", icon: Compass },
  { to: "/contacts", label: "Contacts", zh: "联系人", icon: Users },
  { to: "/calls", label: "Calls", zh: "通话", icon: PhoneCall },
  { to: "/settings", label: "Settings", zh: "设置", icon: Settings },
];

export default function AppShell() {
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen bg-page">
      <aside className="flex w-56 shrink-0 flex-col border-r border-slate-200 bg-white" data-testid="sidebar">
        <div className="px-4 py-4">
          <Logo />
        </div>
        <nav className="flex-1 space-y-0.5 px-2">
          {NAV.map(({ to, label, zh, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              data-testid={`nav-${label.toLowerCase()}`}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span className="font-medium">{label}</span>
              <span className="ml-auto text-xs opacity-60">{zh}</span>
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-200 p-3">
          <p className="truncate text-sm font-medium text-slate-900">{user?.name || user?.email}</p>
          <p className="truncate text-xs text-slate-500">{user?.is_demo ? "Demo account" : user?.email}</p>
          <button
            onClick={logout}
            data-testid="sign-out"
            className="mt-2 flex items-center gap-2 text-xs text-slate-500 hover:text-slate-900"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1">
        <Outlet />
      </main>
    </div>
  );
}
