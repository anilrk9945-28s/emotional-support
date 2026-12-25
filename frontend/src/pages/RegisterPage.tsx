import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Logo } from "../components/Logo";

export const RegisterPage: React.FC = () => {
  const { registerGuardian } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    relationship: "Daughter / Son",
    password: "",
    confirm_password: "",
    terms_accepted: false,
  });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    if (!form.terms_accepted) {
      setError("Please accept the Terms and Privacy Policy.");
      return;
    }
    setSubmitting(true);
    try {
      await registerGuardian(form);
      navigate("/patients?onboard=1");
    } catch (err: any) {
      setError(err.message || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F5FAFC] px-4 py-10">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block"><Logo /></Link>
          <h1 className="mt-5 text-2xl font-bold text-[#18323D]">Create Guardian Account</h1>
          <p className="mt-1 text-sm text-[#536E7A]">After registration, we will guide you through adding your parent.</p>
        </div>

        <form onSubmit={onSubmit} className="glass-card rounded-3xl p-7 shadow-soft space-y-4">
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-sm font-semibold">Full Name *</label>
              <input
                required
                className="cb-input"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="e.g., Priya Sharma"
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-semibold">Email Address *</label>
              <input
                type="email"
                required
                className="cb-input"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="priya@example.com"
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-semibold">Phone Number *</label>
              <input
                required
                className="cb-input"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91 98765 43210"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-sm font-semibold">Relationship with Patient *</label>
              <select
                className="cb-input"
                value={form.relationship}
                onChange={(e) => setForm({ ...form, relationship: e.target.value })}
              >
                <option value="Daughter">Daughter</option>
                <option value="Son">Son</option>
                <option value="Daughter / Son">Daughter / Son</option>
                <option value="Grandchild">Grandchild</option>
                <option value="Spouse">Spouse</option>
                <option value="Sibling">Sibling</option>
                <option value="Caregiver">Authorized Family Caregiver</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-sm font-semibold">Password * (min 8 chars)</label>
              <input
                type="password"
                required
                minLength={8}
                className="cb-input"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-semibold">Confirm Password *</label>
              <input
                type="password"
                required
                minLength={8}
                className="cb-input"
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
              />
            </div>
          </div>

          <label className="flex items-start gap-2.5 rounded-xl bg-[#F5FAFC] p-3 text-xs text-[#536E7A] cursor-pointer">
            <input
              type="checkbox"
              checked={form.terms_accepted}
              onChange={(e) => setForm({ ...form, terms_accepted: e.target.checked })}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#176B87]"
            />
            <span>
              I agree to the Terms of Use and Privacy Policy. I understand CareBridge AI requires separate explicit
              authorization before cloning any speaker&apos;s voice or uploading private family photos.
            </span>
          </label>

          <button type="submit" disabled={submitting} className="cb-btn-primary w-full py-3">
            {submitting ? "Creating account..." : "Register & Continue to Patient Onboarding"}
          </button>

          <p className="text-center text-sm text-[#536E7A]">
            Already registered?{" "}
            <Link to="/login" className="font-semibold text-[#176B87] hover:underline">
              Sign In
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
};
