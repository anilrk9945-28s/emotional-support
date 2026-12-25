import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Logo } from "../components/Logo";
import { ArrowRight } from "lucide-react";

export const LoginPage: React.FC = () => {
  const { loginGuardian } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginGuardian(email, password);
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F5FAFC] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block"><Logo /></Link>
          <h1 className="mt-5 text-2xl font-bold text-[#18323D]">Guardian Sign In</h1>
          <p className="mt-1 text-sm text-[#536E7A]">Manage schedules, family voice, and alerts for your loved ones.</p>
        </div>

        <form onSubmit={onSubmit} className="glass-card rounded-3xl p-7 shadow-soft space-y-4">
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-semibold text-[#18323D]">Email address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="cb-input"
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-sm font-semibold text-[#18323D]">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="cb-input"
              placeholder="Enter your password"
            />
          </div>

          <button type="submit" disabled={submitting} className="cb-btn-primary w-full py-3">
            {submitting ? "Signing in..." : "Sign In"} <ArrowRight className="h-4 w-4" />
          </button>

          <div className="pt-2 text-center text-sm text-[#536E7A] space-y-2">
            <p>
              New to CareBridge AI?{" "}
              <Link to="/register" className="font-semibold text-[#176B87] hover:underline">
                Create guardian account
              </Link>
            </p>
            <p>
              Are you an elderly patient?{" "}
              <Link to="/patient-login" className="font-semibold text-[#176B87] hover:underline">
                Sign in with Mobile &amp; PIN
              </Link>
            </p>
          </div>
        </form>
      </div>
    </div>
  );
};
