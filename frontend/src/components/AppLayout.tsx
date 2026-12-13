import { NavLink, Outlet } from "react-router-dom";
import { LayoutDashboard, PenSquare, ClipboardCheck } from "lucide-react";

const navigation = [
  { to: "/create", label: "Create", icon: PenSquare },
  { to: "/review", label: "Review", icon: ClipboardCheck },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
];

export default function AppLayout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <NavLink to="/create" className="text-xl font-bold tracking-tight">
            <span className="text-indigo-600">Post</span>Gate
            <span className="ml-2 text-xs font-medium text-slate-400">AI</span>
          </NavLink>

          <nav className="flex flex-wrap gap-2">
            {navigation.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100"
                  }`
                }
              >
                <Icon size={16} />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-8">
        <Outlet />
      </main>
    </div>
  );
}
