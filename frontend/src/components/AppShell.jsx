import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Compass, LogOut, Menu, Network, PhoneCall, Settings, Sun, Users, X } from "lucide-react";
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

// Booked's app sidebar: one row style for every item (40px tall, 15px text, 18px icon, 8px radius),
// the active page is a quiet grey fill (no accent); Settings / Sign out sit in their own group under a hairline.
const ROW = "flex h-10 items-center gap-3 rounded-lg px-3 text-[15px] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2";
const ICON = "h-[18px] w-[18px] shrink-0";

function Item({ to, k, icon: Icon, label }) {
  return (
    <NavLink
      to={to}
      data-testid={`nav-${k}`}
      className={({ isActive }) => `${ROW} ${isActive ? "bg-fill font-medium text-ink" : "text-body hover:bg-fill hover:text-ink"}`}
    >
      <Icon className={ICON} strokeWidth={1.75} />
      <span className="truncate">{label}</span>
    </NavLink>
  );
}

export default function AppShell() {
  const { user, logout } = useAuth();
  const { t, lang, setLang } = useT();
  const [menu, setMenu] = useState(false); // phones: the sidebar opens as a menu
  const { pathname } = useLocation();
  useEffect(() => setMenu(false), [pathname]);
  useEffect(() => {
    if (!menu) return undefined;
    const esc = (e) => e.key === "Escape" && setMenu(false);
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [menu]);

  const main = NAV.filter((n) => n.key !== "settings");
  const settings = NAV.find((n) => n.key === "settings");
  const name = user?.name || user?.email;
  const initial = (name || "?").trim().charAt(0).toUpperCase();

  return (
    <div className="flex min-h-screen flex-col bg-fog md:flex-row">
      <header className="flex h-14 items-center justify-between border-b border-hairline bg-mist px-4 md:hidden" data-testid="mobile-bar">
        <Logo small />
        <button onClick={() => setMenu(true)} aria-label={t("common.menu")} aria-expanded={menu} data-testid="menu-open"
          className="-mr-1.5 grid h-9 w-9 place-items-center rounded-lg text-ink transition-colors hover:bg-fill">
          <Menu className="h-5 w-5" strokeWidth={1.75} />
        </button>
      </header>
      {menu && <div className="fixed inset-0 z-40 bg-ink/30 md:hidden" onClick={() => setMenu(false)} data-testid="mobile-menu-backdrop" />}
      <aside
        className={`${menu ? "fixed inset-y-0 left-0 z-50 flex w-[272px] max-w-[85vw] overflow-y-auto shadow-[0_0_48px_rgba(39,41,45,0.12)]" : "hidden"} shrink-0 flex-col border-r border-hairline bg-mist px-3 py-5 md:sticky md:top-0 md:z-auto md:flex md:h-screen md:w-56 md:overflow-y-auto md:shadow-none lg:w-60`}
        data-testid={menu ? "mobile-menu" : "sidebar"}
      >
        {/* logo + the business under it */}
        <div className="flex items-start justify-between gap-2 px-2 pb-6 lg:px-3">
          <div className="min-w-0">
            <Logo />
            {name && <p className="mt-1 truncate text-sm text-body">{name}</p>}
          </div>
          {menu && (
            <button onClick={() => setMenu(false)} aria-label={t("common.close")}
              className="-mr-1 grid h-8 w-8 shrink-0 place-items-center rounded-lg text-body transition-colors hover:bg-fill hover:text-ink md:hidden">
              <X className="h-4 w-4" strokeWidth={1.75} />
            </button>
          )}
        </div>

        <nav className="flex flex-1 flex-col gap-1">
          {main.map(({ to, key, icon }) => (
            <Item key={to} to={to} k={key} icon={icon} label={t(`nav.${key}`)} />
          ))}
        </nav>

        {/* language + the account, quiet, above the Settings / Sign out group */}
        <div className="space-y-3 px-1 pb-3 pt-6">
          <div className="grid grid-cols-2 rounded-lg bg-fill p-0.5 text-[13px]" role="group" aria-label={t("common.language")} data-testid="lang-switch">
            {[
              ["en", "EN"],
              ["zh", "中文"],
            ].map(([k, label]) => (
              <button
                key={k}
                onClick={() => setLang(k)}
                data-testid={`lang-${k}`}
                aria-pressed={lang === k}
                className={`h-7 rounded-md transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ink ${lang === k ? "bg-white text-ink ring-1 ring-hairline" : "text-body hover:text-ink"}`}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2.5 px-2" data-testid="account-block">
            <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-fill text-[12px] font-medium text-ink" aria-hidden="true">{initial}</span>
            <p className="min-w-0 truncate text-[13px] text-body">{user?.is_demo ? t("common.demoAccount") : user?.email}</p>
          </div>
        </div>

        <div className="flex flex-col gap-1 border-t border-hairline pt-3">
          {settings && <Item to={settings.to} k={settings.key} icon={settings.icon} label={t(`nav.${settings.key}`)} />}
          <button onClick={logout} data-testid="sign-out" className={`${ROW} text-body hover:bg-fill hover:text-ink`}>
            <LogOut className={ICON} strokeWidth={1.75} />
            <span className="truncate">{t("common.signOut")}</span>
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 bg-fog">
        <Outlet />
      </main>
      <Tour />
    </div>
  );
}
