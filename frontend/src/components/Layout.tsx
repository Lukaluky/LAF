import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";

export function Layout() {
  const { user, isStaff, logout } = useAuth();

  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <NavLink to="/" className="brand">
            <img src="/favicon.svg" alt="" width={28} height={28} />
            FoundIt
          </NavLink>
          <nav className="nav">
            <NavLink to="/" end>Found items</NavLink>
            <NavLink to="/lost">I lost something</NavLink>
            <NavLink to="/report">I found something</NavLink>
            <NavLink to="/me">My activity</NavLink>
            {isStaff && <NavLink to="/staff/claims">Claims</NavLink>}
            {isStaff && <NavLink to="/staff/reports">Reports</NavLink>}
            {isStaff && <NavLink to="/staff/audit">Audit</NavLink>}
          </nav>
          <div className="user">
            <span className="user-id" title={user?.email}>
              {user?.full_name}
              <small>{isStaff ? "staff" : user?.student_id}</small>
            </span>
            <button className="btn btn-ghost" onClick={logout}>Log out</button>
          </div>
        </div>
      </header>
      <main className="container page">
        <Outlet />
      </main>
      <footer className="container footer muted">FoundIt · SDU campus lost-and-found</footer>
    </>
  );
}
