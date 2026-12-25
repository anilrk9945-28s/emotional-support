import React from "react";
import { Link } from "react-router-dom";
import {
  Mic,
  Phone,
  Globe,
  Heart,
  ShieldCheck,
  BellRing,
  CheckCircle2,
  Clock,
  ArrowRight,
  Lock,
  Smartphone,
} from "lucide-react";
import { Logo } from "../components/Logo";

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#F5FAFC] text-[#18323D]">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[#176B87]/10 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <Logo />
          <nav className="hidden items-center gap-7 text-sm font-medium text-[#536E7A] md:flex">
            <a href="#how-it-works" className="hover:text-[#176B87]">How It Works</a>
            <a href="#features" className="hover:text-[#176B87]">Features</a>
            <a href="#benefits" className="hover:text-[#176B87]">Benefits</a>
            <a href="#privacy" className="hover:text-[#176B87]">Privacy & Security</a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link to="/patient-login" className="hidden sm:inline-flex cb-btn-secondary py-2 px-3.5 text-xs">
              Patient Portal
            </Link>
            <Link to="/login" className="cb-btn-secondary py-2 px-4">
              Login
            </Link>
            <Link to="/register" className="cb-btn-primary py-2 px-4">
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#176B87] via-[#155F78] to-[#0F4356] text-white">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-[#64CCC5]/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 -left-24 h-96 w-96 rounded-full bg-[#FFB86B]/15 blur-3xl" />

        <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 py-20 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-24">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-4 py-1.5 text-xs font-semibold text-[#DAFFFB]">
              <Heart className="h-3.5 w-3.5 text-[#FFB86B]" /> Built for elderly parents living away from family
            </div>
            <h1 className="text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl lg:text-[54px]">
              Your Family&apos;s Voice, <span className="text-[#64CCC5]">Their Everyday Companion.</span>
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-white/85 sm:text-lg">
              CareBridge AI sends gentle, consent-based family-voice medication reminders in Kannada, English, Hindi,
              Tamil, and Telugu—across both smartphones and basic keypad phones—paired with patient acknowledgment
              tracking and heartwarming family memory videos.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link
                to="/register"
                className="inline-flex items-center gap-2 rounded-xl bg-[#FFB86B] px-6 py-3.5 text-sm font-bold text-[#18323D] shadow-lg transition hover:bg-[#ffaa4c]"
              >
                Register as Guardian <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/patient-login"
                className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-6 py-3.5 text-sm font-semibold text-white transition hover:bg-white/20"
              >
                Open Patient View (No Email Needed)
              </Link>
            </div>
            <p className="text-xs text-white/70">
              CareBridge AI supports families and complements—never replaces—doctors, caregivers, or human love.
            </p>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-3xl border border-white/20 bg-white/10 p-6 backdrop-blur-lg shadow-2xl space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#DAFFFB]">
                  Sample Morning Reminder
                </span>
                <span className="rounded-full bg-[#FFB86B]/20 px-2.5 py-0.5 text-[11px] font-semibold text-[#FFB86B]">
                  Kannada • IVR + App
                </span>
              </div>
              <div className="rounded-2xl bg-white p-5 text-[#18323D] shadow-soft space-y-3">
                <p className="text-sm font-semibold text-[#176B87]">“ಶುಭೋದಯ ಅಮ್ಮಾ!”</p>
                <p className="text-sm leading-relaxed text-[#536E7A]">
                  “ನಿಮ್ಮ ಬೆಳಗಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ. ವೈದ್ಯರು ಹೇಳಿದಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. ನಾವೆಲ್ಲರೂ ನಿಮ್ಮನ್ನು ತುಂಬಾ ಪ್ರೀತಿಸುತ್ತೇವೆ!”
                </p>
                <div className="grid grid-cols-3 gap-2 pt-2 text-center text-[11px] font-semibold">
                  <div className="rounded-xl bg-emerald-50 p-2 text-emerald-800">Press 1<br />Taken</div>
                  <div className="rounded-xl bg-amber-50 p-2 text-amber-800">Press 2<br />Not Taken</div>
                  <div className="rounded-xl bg-sky-50 p-2 text-sky-800">Press 3<br />Later</div>
                </div>
              </div>
              <div className="flex items-center gap-3 rounded-2xl bg-white/10 p-3.5 text-xs text-white/90">
                <CheckCircle2 className="h-5 w-5 shrink-0 text-[#64CCC5]" />
                Works on basic keypad phones via outbound voice calls &amp; SMS—no email or smartphone required.
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Project Introduction */}
      <section className="mx-auto max-w-5xl px-4 py-16 text-center sm:px-6 lg:px-8">
        <h2 className="text-2xl font-bold text-[#18323D] sm:text-3xl">Bridging Distance with Care &amp; Familiarity</h2>
        <p className="mx-auto mt-4 max-w-3xl text-base leading-relaxed text-[#536E7A]">
          Millions of elderly parents live in their hometowns while their children study or work in another city or
          state. CareBridge AI brings together reliable guardian-configured medication reminders, patient acknowledgment
          alerts, and emotionally comforting family memory moments—so every reminder sounds warm, respectful, and familiar.
        </p>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="bg-white py-16 border-y border-[#176B87]/10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-12">
            <span className="text-xs font-bold uppercase tracking-widest text-[#176B87]">Simple 4-Step Workflow</span>
            <h2 className="mt-2 text-3xl font-bold">How CareBridge AI Works</h2>
          </div>
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {[
              { step: "01", title: "Onboard Your Parent", desc: "Register mobile number, preferred language, device type (smartphone or keypad), emergency contacts, and explicit consent." },
              { step: "02", title: "Enter Prescribed Schedule", desc: "Add guardian-entered medication timings and doctor instructions. CareBridge AI never recommends medicines or dosages." },
              { step: "03", title: "Authorize Family Voice", desc: "Record or upload consented voice samples and configure warm morning, afternoon, evening, or night reminders." },
              { step: "04", title: "Track & Stay Connected", desc: "Receive alerts on missed acknowledgments, view live reports, and delight parents with approved family memory videos." },
            ].map((item) => (
              <div key={item.step} className="rounded-2xl border border-[#176B87]/12 bg-[#F5FAFC] p-6 shadow-sm">
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#176B87] text-sm font-bold text-white">
                  {item.step}
                </span>
                <h3 className="mt-4 text-lg font-bold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#536E7A]">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="text-center mb-12">
          <span className="text-xs font-bold uppercase tracking-widest text-[#176B87]">Complete Platform</span>
          <h2 className="mt-2 text-3xl font-bold">Designed for Reliability &amp; Warmth</h2>
        </div>
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {[
            { icon: Mic, title: "Consent-Based Family Voice", desc: "Record or upload authorized voice samples, preview generated reminders, and revoke consent anytime." },
            { icon: Phone, title: "Keypad Phone IVR & SMS", desc: "Automated outbound calls with DTMF keypad replies (1=Taken, 2=Not taken, 3=Later) plus SMS provider integration." },
            { icon: Globe, title: "5 Indian Languages", desc: "Natural, culturally warm messaging in Kannada, English, Hindi, Tamil, and Telugu with live preview." },
            { icon: BellRing, title: "Escalation & Caregiver Alerts", desc: "Gentle follow-ups and deduplicated guardian alerts for no-response, not-taken, or call failure events." },
            { icon: Heart, title: "Family Memory Videos", desc: "Upload family photos and messages to play comforting AI-labeled memory slideshows after medication check-ins." },
            { icon: Smartphone, title: "Ultra-Simple Patient Portal", desc: "Large text, high contrast, audio playback, zero-email PIN login, and a dedicated emergency SOS button." },
          ].map((f) => (
            <div key={f.title} className="glass-card rounded-2xl p-6 shadow-soft transition hover:-translate-y-0.5">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#64CCC5]/20 text-[#176B87]">
                <f.icon className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-lg font-bold">{f.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[#536E7A]">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Benefits & Privacy */}
      <section id="benefits" className="bg-white py-16 border-t border-[#176B87]/10">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-2 lg:px-8">
          <div className="space-y-4">
            <span className="text-xs font-bold uppercase tracking-widest text-[#176B87]">Benefits for Elderly Parents</span>
            <h2 className="text-3xl font-bold">Independence with Family Reassurance</h2>
            <ul className="space-y-3 pt-2 text-sm text-[#536E7A]">
              {[
                "No confusing apps or email accounts required to participate.",
                "Consistent, gentle reminders spoken in their preferred language and tone.",
                "Comforting family memories reduce feelings of isolation between calls.",
                "Immediate access to guardian and emergency contact numbers.",
                "Clear honesty: no-response is never assumed to mean a skipped dose.",
              ].map((pt) => (
                <li key={pt} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[#176B87]" />
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
          </div>

          <div id="privacy" className="rounded-3xl bg-[#F5FAFC] border border-[#176B87]/15 p-8 space-y-4">
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#176B87] text-white">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <h3 className="text-2xl font-bold">Privacy, Consent &amp; Security First</h3>
            <div className="grid gap-3 text-sm text-[#536E7A]">
              <div className="flex items-start gap-2.5"><Lock className="h-4 w-4 mt-0.5 text-[#176B87] shrink-0" /><span><strong>Private Media Access:</strong> Voice recordings, family photos, and videos are never served via public URLs—every read checks JWT ownership.</span></div>
              <div className="flex items-start gap-2.5"><CheckCircle2 className="h-4 w-4 mt-0.5 text-[#176B87] shrink-0" /><span><strong>Explicit Voice Consent:</strong> Mandatory speaker authorization before voice model creation, with one-click revocation and deletion.</span></div>
              <div className="flex items-start gap-2.5"><Clock className="h-4 w-4 mt-0.5 text-[#176B87] shrink-0" /><span><strong>Transparent AI Labeling:</strong> Synthesized audio and family memory compilations are clearly marked as AI-generated.</span></div>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-[#18323D] text-white/80 py-12">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div className="space-y-2">
            <Logo light />
            <p className="text-xs text-white/60 max-w-sm">
              “Your Family&apos;s Voice, Their Everyday Companion.” Designed for medication reminder support and emotional
              companionship—never a replacement for clinicians or emergency services.
            </p>
          </div>
          <div className="flex flex-wrap gap-5 text-sm">
            <Link to="/login" className="hover:text-[#64CCC5]">Guardian Login</Link>
            <Link to="/register" className="hover:text-[#64CCC5]">Register</Link>
            <Link to="/patient-login" className="hover:text-[#64CCC5]">Patient Portal</Link>
          </div>
        </div>
      </footer>
    </div>
  );
};
