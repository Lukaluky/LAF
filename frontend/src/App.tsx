import { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { AuditPage } from "./pages/AuditPage";
import { AuthPage } from "./pages/AuthPage";
import { ItemPage } from "./pages/ItemPage";
import { LostPage } from "./pages/LostPage";
import { MyPage } from "./pages/MyPage";
import { ReportPage } from "./pages/ReportPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SearchPage } from "./pages/SearchPage";
import { StaffClaimsPage } from "./pages/StaffClaimsPage";

function RequireAuth({ children, staff = false }: { children: ReactNode; staff?: boolean }) {
  const { user, loading, isStaff } = useAuth();
  const location = useLocation();
  if (loading) return <div className="container page"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (staff && !isStaff) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return null;
  return user ? <Navigate to="/" replace /> : <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><AuthPage mode="login" /></GuestOnly>} />
      <Route path="/register" element={<GuestOnly><AuthPage mode="register" /></GuestOnly>} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<SearchPage />} />
        <Route path="items/:id" element={<ItemPage />} />
        <Route path="lost" element={<LostPage />} />
        <Route path="report" element={<ReportPage />} />
        <Route path="me" element={<MyPage />} />
        <Route path="staff/claims" element={<RequireAuth staff><StaffClaimsPage /></RequireAuth>} />
        <Route path="staff/reports" element={<RequireAuth staff><ReportsPage /></RequireAuth>} />
        <Route path="staff/audit" element={<RequireAuth staff><AuditPage /></RequireAuth>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
