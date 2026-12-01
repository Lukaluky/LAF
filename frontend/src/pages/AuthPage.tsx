import { FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/ui";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";
  const [studentId, setStudentId] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const isLogin = mode === "login";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (isLogin) await login(studentId.trim(), password);
      else await register(studentId.trim(), fullName, password);
      navigate(from, { replace: true });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-hero">
        <img src="/favicon.svg" alt="" width={56} height={56} />
        <h1>FoundIt</h1>
        <p>Campus lost-and-found for SDU. Register what you found, search for what you lost, and get an email
          when someone finds something with your student ID.</p>
      </div>
      <form className="card auth-card" onSubmit={submit}>
        <h2>{isLogin ? "Log in" : "Create account"}</h2>
        <ErrorBox error={error} />
        <label>
          Student ID
          <input value={studentId} onChange={(e) => setStudentId(e.target.value)} placeholder="220107143"
                 autoComplete="username" pattern={isLogin ? undefined : "\\d{9}"} title="9 digits" required autoFocus />
        </label>
        {!isLogin && (
          <label>
            Full name
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" minLength={2} required />
          </label>
        )}
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete={isLogin ? "current-password" : "new-password"} minLength={isLogin ? 1 : 8} required />
        </label>
        {!isLogin && /^\d{9}$/.test(studentId) && (
          <p className="hint">Notifications will go to {studentId}@stu.sdu.edu.kz</p>
        )}
        <button className="btn btn-primary" disabled={busy}>
          {busy ? "Please wait…" : isLogin ? "Log in" : "Create account"}
        </button>
        <p className="muted center">
          {isLogin
            ? <>No account? <Link to="/register">Register with your student ID</Link></>
            : <>Already registered? <Link to="/login">Log in</Link></>}
        </p>
      </form>
    </div>
  );
}
