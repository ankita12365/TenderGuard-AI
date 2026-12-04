import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";

const NAV_LINKS = [
  { to: "/",         label: "Dashboard",  end: true  },
  { to: "/tenders",  label: "Tenders",    end: false },
  { to: "/upload",   label: "Data Upload", end: false, adminOnly: true },
];

export default function Navbar() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <nav className="bg-brand-900 text-white shadow-lg sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">

          {/* Logo */}
          <div className="flex items-center gap-2.5">
            <span className="text-2xl" aria-hidden>🛡️</span>
            <div>
              <span className="font-bold text-base tracking-tight leading-none">TenderGuard AI</span>
              <span className="ml-2 text-[10px] bg-brand-700 text-blue-200 px-2 py-0.5 rounded-full align-middle">
                PROTOTYPE
              </span>
            </div>
          </div>

          {/* Nav links */}
          <div className="flex items-center gap-1">
            {NAV_LINKS.filter(l => !l.adminOnly || isAdmin).map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-brand-700 text-white"
                      : "text-blue-200 hover:bg-brand-800 hover:text-white"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </div>

          {/* User chip */}
          {user && (
            <div className="flex items-center gap-3">
              <div className="text-right hidden sm:block">
                <p className="text-xs font-medium text-white leading-none">{user.name}</p>
                <p className="text-[10px] text-blue-300 mt-0.5 capitalize">{user.role}</p>
              </div>
              <button
                onClick={handleLogout}
                className="text-xs bg-brand-800 hover:bg-red-700 text-blue-200 hover:text-white
                           px-3 py-1.5 rounded-md transition-colors"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}
