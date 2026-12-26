import React, { useEffect, useState, useCallback } from "react";
import { Download, Bell, BellOff, CheckCircle2, AlertCircle, Smartphone, Send } from "lucide-react";
import { apiRequest } from "../api/client";

interface BeforeInstallPromptEvent extends Event {
  readonly platforms: string[];
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

type PermState = NotificationPermission | "unsupported";

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

export const PatientPwaPanel: React.FC = () => {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [isInstalled, setIsInstalled] = useState(false);
  const [installNote, setInstallNote] = useState<string | null>(null);

  const pushSupported =
    typeof window !== "undefined" &&
    "Notification" in window &&
    "serviceWorker" in navigator &&
    "PushManager" in window;

  const [notifPerm, setNotifPerm] = useState<PermState>(() => {
    if (typeof window === "undefined" || !("Notification" in window)) return "unsupported";
    return Notification.permission;
  });
  const [isSubscribed, setIsSubscribed] = useState(false);
  const [activeDevices, setActiveDevices] = useState(0);
  const [busyPush, setBusyPush] = useState(false);
  const [notifNote, setNotifNote] = useState<string | null>(null);

  const isIos =
    typeof navigator !== "undefined" && /iphone|ipad|ipod/i.test(navigator.userAgent);

  const syncSubscriptionState = useCallback(async () => {
    try {
      const info = await apiRequest<{ active_devices: number }>("/push/subscriptions");
      setActiveDevices(info.active_devices || 0);
    } catch {
      // ignore if unavailable
    }
    if (!pushSupported) return;
    try {
      const reg = await navigator.serviceWorker.ready;
      const existing = await reg.pushManager.getSubscription();
      setIsSubscribed(Boolean(existing));
    } catch {
      // ignore
    }
  }, [pushSupported]);

  useEffect(() => {
    if (typeof window === "undefined") return;

    const standalone =
      window.matchMedia?.("(display-mode: standalone)")?.matches ||
      (window.navigator as Navigator & { standalone?: boolean }).standalone === true;
    setIsInstalled(Boolean(standalone));

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      setInstallNote(null);
    };

    const onAppInstalled = () => {
      setIsInstalled(true);
      setDeferredPrompt(null);
      setInstallNote("CareBridge AI is now installed on your phone!");
    };

    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("appinstalled", onAppInstalled);
    syncSubscriptionState();

    return () => {
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("appinstalled", onAppInstalled);
    };
  }, [syncSubscriptionState]);

  const handleInstallClick = async () => {
    setInstallNote(null);
    if (!deferredPrompt) {
      if (isIos) {
        setInstallNote("On iPhone/iPad Safari, tap Share and then choose “Add to Home Screen”.");
      } else {
        setInstallNote(
          "In Chrome on Android, tap the ⋮ menu and choose “Install app” or “Add to Home screen”."
        );
      }
      return;
    }

    try {
      await deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      if (choice.outcome === "accepted") {
        setIsInstalled(true);
        setInstallNote("Installing CareBridge AI to your home screen!");
      } else {
        setInstallNote("You can install CareBridge AI anytime using this button.");
      }
      setDeferredPrompt(null);
    } catch {
      setInstallNote("Could not open the install prompt on this browser.");
    }
  };

  const handleEnablePush = async () => {
    setNotifNote(null);
    if (!pushSupported) {
      setNotifPerm("unsupported");
      setNotifNote("This browser does not support Web Push notifications. Try Chrome on Android or desktop.");
      return;
    }

    setBusyPush(true);
    try {
      const permission = await Notification.requestPermission();
      setNotifPerm(permission);
      if (permission !== "granted") {
        setNotifNote(
          permission === "denied"
            ? "Notifications are blocked in your browser settings. Please allow them in site settings."
            : "Notification permission was dismissed."
        );
        return;
      }

      // Fetch ONLY the public VAPID key from Flask
      const keyData = await apiRequest<{ configured: boolean; public_key: string | null }>(
        "/push/vapid-public-key"
      );
      if (!keyData.configured || !keyData.public_key) {
        setNotifNote("Web Push is not configured on the server yet (missing VAPID keys).");
        return;
      }

      const registration = await navigator.serviceWorker.ready;
      let subscription = await registration.pushManager.getSubscription();
      if (!subscription) {
        subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(keyData.public_key) as BufferSource,
        });
      }

      const subJson = subscription.toJSON();
      const saved = await apiRequest<{ active_devices: number; message: string }>("/push/subscribe", {
        method: "POST",
        body: JSON.stringify(subJson),
      });

      setIsSubscribed(true);
      setActiveDevices(saved.active_devices || 1);
      setNotifNote(saved.message || "Push notifications enabled for this device!");
    } catch (err: any) {
      setNotifNote(err?.message || "Could not enable push notifications on this device.");
    } finally {
      setBusyPush(false);
    }
  };

  const handleTestPush = async () => {
    setNotifNote(null);
    setBusyPush(true);
    try {
      const res = await apiRequest<{ sent: number; total_devices: number; errors: string[] }>("/push/test", {
        method: "POST",
      });
      setNotifNote(`Test Web Push sent to ${res.sent} of ${res.total_devices} registered device(s)!`);
    } catch (err: any) {
      setNotifNote(err?.message || "Could not send test push notification.");
    } finally {
      setBusyPush(false);
    }
  };

  const handleUnsubscribe = async () => {
    setBusyPush(true);
    setNotifNote(null);
    try {
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.getSubscription();
      const endpoint = sub?.endpoint;
      if (sub) await sub.unsubscribe();
      const res = await apiRequest<{ active_devices: number }>("/push/unsubscribe", {
        method: "POST",
        body: JSON.stringify({ endpoint }),
      });
      setIsSubscribed(false);
      setActiveDevices(res.active_devices || 0);
      setNotifNote("Turned off push notifications on this device.");
    } catch (err: any) {
      setNotifNote(err?.message || "Could not unsubscribe this device.");
    } finally {
      setBusyPush(false);
    }
  };

  return (
    <section
      aria-label="App installation and reminder notifications"
      className="rounded-3xl bg-white p-5 shadow-soft border-2 border-[#176B87]/15 space-y-4"
    >
      {/* Install App */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#176B87]/10 text-[#176B87]">
            <Smartphone className="h-6 w-6" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-[#18323D]">Install CareBridge AI App</h2>
            <p className="text-sm text-[#536E7A]">
              {isInstalled
                ? "Installed on this device for quick one-tap access."
                : "Add CareBridge AI to your phone home screen like a regular app."}
            </p>
          </div>
        </div>
        {isInstalled ? (
          <span className="inline-flex items-center justify-center gap-1.5 rounded-2xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-sm font-bold text-emerald-800 shrink-0">
            <CheckCircle2 className="h-5 w-5" /> Installed
          </span>
        ) : (
          <button
            type="button"
            onClick={handleInstallClick}
            className="inline-flex items-center justify-center gap-2 rounded-2xl bg-[#176B87] px-5 py-3.5 text-base font-bold text-white shadow-sm transition hover:bg-[#115066] shrink-0"
          >
            <Download className="h-5 w-5" /> Install App
          </button>
        )}
      </div>

      {installNote && (
        <p role="status" className="rounded-xl bg-[#F5FAFC] px-3.5 py-2.5 text-sm text-[#18323D]">
          {installNote}
        </p>
      )}

      <div className="border-t border-slate-100 pt-4 space-y-3">
        {/* Web Push Notification Permission Setup */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#FFB86B]/20 text-[#18323D]">
              <Bell className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-[#18323D]">Medicine Push Notifications</h2>
              <p className="text-sm text-[#536E7A]">
                {!pushSupported && "This browser does not support Web Push notifications."}
                {pushSupported && isSubscribed && `Active on this device • ${activeDevices} device(s) registered for your account.`}
                {pushSupported && !isSubscribed && notifPerm === "denied" && "Notifications are blocked in browser settings."}
                {pushSupported && !isSubscribed && notifPerm !== "denied" && "Tap to receive medicine reminders even when the app tab is closed."}
              </p>
            </div>
          </div>

          {!pushSupported ? (
            <span className="inline-flex items-center justify-center gap-1.5 rounded-2xl bg-slate-100 border border-slate-200 px-4 py-3 text-sm font-bold text-slate-600 shrink-0">
              <AlertCircle className="h-5 w-5" /> Unsupported
            </span>
          ) : isSubscribed ? (
            <span className="inline-flex items-center justify-center gap-1.5 rounded-2xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-sm font-bold text-emerald-800 shrink-0">
              <CheckCircle2 className="h-5 w-5" /> Push ON
            </span>
          ) : (
            <button
              type="button"
              disabled={busyPush}
              onClick={handleEnablePush}
              className="inline-flex items-center justify-center gap-2 rounded-2xl border-2 border-[#176B87] bg-white px-5 py-3 text-base font-bold text-[#176B87] transition hover:bg-[#DAFFFB]/40 disabled:opacity-60 shrink-0"
            >
              <Bell className="h-5 w-5" /> {busyPush ? "Enabling..." : "Enable Notifications"}
            </button>
          )}
        </div>

        {pushSupported && isSubscribed && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busyPush}
              onClick={handleTestPush}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#176B87] px-4 py-2 text-sm font-bold text-white hover:bg-[#115066] disabled:opacity-60"
            >
              <Send className="h-4 w-4" /> Send Test Notification
            </button>
            <button
              type="button"
              disabled={busyPush}
              onClick={handleUnsubscribe}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-[#536E7A] hover:bg-rose-50 hover:text-rose-700 disabled:opacity-60"
            >
              <BellOff className="h-4 w-4" /> Turn Off on This Device
            </button>
          </div>
        )}

        {notifNote && (
          <p role="status" className="rounded-xl bg-[#F5FAFC] px-3.5 py-2.5 text-sm text-[#18323D]">
            {notifNote}
          </p>
        )}
      </div>
    </section>
  );
};
