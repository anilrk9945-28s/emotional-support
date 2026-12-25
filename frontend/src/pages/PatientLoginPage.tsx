import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Logo } from "../components/Logo";
import { Smartphone } from "lucide-react";

export const PatientLoginPage: React.FC = () => {
  const { loginPatient } = useAuth();
  const navigate = useNavigate();
  const [mobile, setMobile] = useState("");
  const [pin, setPin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginPatient(mobile, pin);
      navigate("/patient");
    } catch (err: any) {
      setError(err.message || "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F5FAFC] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block"><Logo /></Link>
          <div className="mx-auto mt-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#176B87] text-white">
            <Smartphone className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-3xl font-bold text-[#18323D]">Patient Portal</h1>
          <p className="mt-2 text-base text-[#536E7A]">No email needed. Enter your mobile number and family PIN.</p>
        </div>

        <form onSubmit={onSubmit} className="glass-card rounded-3xl p-8 shadow-soft space-y-5">
          {error && (
            <div className="rounded-xl border-2 border-rose-300 bg-rose-50 p-4 text-base font-medium text-rose-800">
              {error}
            </div>
          )}

          <div>
            <label className="mb-2 block text-lg font-bold text-[#18323D]">Mobile Number</label>
            <input
              type="tel"
              required
              value={mobile}
              onChange={(e) => setMobile(e.target.value)}
              className="cb-input py-4 text-xl"
              placeholder="+91 98000 11122"
            />
          </div>

          <div>
            <label className="mb-2 block text-lg font-bold text-[#18323D]">Family Access PIN</label>
            <input
              type="password"
              inputMode="numeric"
              required
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              className="cb-input py-4 text-2xl tracking-widest text-center"
              placeholder="••••••"
              maxLength={6}
            />
          </div>

          <button type="submit" disabled={submitting} className="cb-btn-primary w-full py-4 text-lg">
            {submitting ? "Opening..." : "Open My Reminders"}
          </button>

          <p className="text-center text-sm text-[#536E7A]">
            Are you a family member?{" "}
            <Link to="/login" className="font-semibold text-[#176B87] hover:underline">
              Guardian Login
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
};
