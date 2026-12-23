import {
  Activity,
  BarChart3,
  ClipboardList,
  Dumbbell,
  LogOut,
  Sparkles,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

interface NavItem {
  to: string;
  label: string;
  icon: typeof Sparkles;
  end?: boolean;
}

const NAV_ITEMS: readonly NavItem[] = [
  { to: "/", label: "Today", icon: Sparkles, end: true },
  { to: "/workouts", label: "Workouts", icon: Activity },
  { to: "/routines", label: "Routines", icon: ClipboardList },
  { to: "/exercises", label: "Exercises", icon: Dumbbell },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
];

export function AppShell(): React.JSX.Element {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async (): Promise<void> => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 overflow-x-hidden flex flex-col md:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 border-r border-zinc-800/80 bg-zinc-900/60 backdrop-blur">
        <div className="flex items-center gap-2.5 px-5 py-5 border-b border-zinc-800/80">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 border border-emerald-500/30">
            <Dumbbell className="h-5 w-5 text-emerald-400" />
          </div>
          <div>
            <p className="text-base font-bold tracking-tight text-zinc-100">IronTrack</p>
            <p className="text-[11px] text-zinc-400">Progressive Overload</p>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 min-h-[44px] text-sm font-medium transition ${
                    isActive
                      ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                      : "text-zinc-400 hover:bg-zinc-800/70 hover:text-zinc-100 border border-transparent"
                  }`
                }
              >
                <Icon className="h-5 w-5 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-zinc-800/80 p-4 space-y-3">
          {user && (
            <div className="min-w-0">
              <p className="text-sm font-semibold text-zinc-100 truncate">{user.display_name}</p>
              <p className="text-xs text-zinc-400 truncate">{user.email}</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="flex w-full min-h-[44px] items-center justify-center gap-2 rounded-xl border border-zinc-700/80 bg-zinc-900 px-3 text-sm font-medium text-zinc-300 hover:bg-zinc-800 hover:text-zinc-100"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Mobile Top Header */}
      <header className="md:hidden sticky top-0 z-20 flex items-center justify-between border-b border-zinc-800/80 bg-zinc-950/95 px-4 py-2.5 backdrop-blur">
        <div className="flex items-center gap-2 min-w-0">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-500/15 border border-emerald-500/30">
            <Dumbbell className="h-4 w-4 text-emerald-400" />
          </div>
          <span className="text-base font-bold tracking-tight text-zinc-100 truncate">
            IronTrack
          </span>
        </div>
        <button
          type="button"
          onClick={() => void handleLogout()}
          aria-label="Sign Out"
          className="inline-flex h-11 items-center gap-1.5 rounded-xl border border-zinc-800 bg-zinc-900 px-3 text-xs font-medium text-zinc-300 hover:bg-zinc-800"
        >
          <LogOut className="h-4 w-4" />
          <span>Sign Out</span>
        </button>
      </header>

      {/* Main Content Container */}
      <main className="flex-1 md:pl-64 min-w-0 w-full">
        <div className="mx-auto w-full max-w-5xl px-3.5 py-4 pb-24 md:px-8 md:py-7 md:pb-10">
          <Outlet />
        </div>
      </main>

      {/* Mobile Fixed Bottom Navigation */}
      <nav
        aria-label="Primary Mobile Navigation"
        className="md:hidden fixed bottom-0 inset-x-0 z-30 border-t border-zinc-800/90 bg-zinc-950/95 backdrop-blur"
      >
        <div className="grid grid-cols-5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center gap-0.5 py-2 min-h-[56px] text-[11px] font-medium transition ${
                    isActive ? "text-emerald-400" : "text-zinc-400 hover:text-zinc-200"
                  }`
                }
              >
                <Icon className="h-5 w-5" />
                <span className="truncate max-w-full px-0.5">{item.label}</span>
              </NavLink>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
