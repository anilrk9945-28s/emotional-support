/// <reference lib="webworker" />
import { clientsClaim } from "workbox-core";
import { precacheAndRoute, cleanupOutdatedCaches, createHandlerBoundToURL } from "workbox-precaching";
import { registerRoute, NavigationRoute } from "workbox-routing";
import { NetworkOnly } from "workbox-strategies";

declare const self: ServiceWorkerGlobalScope & {
  __WB_MANIFEST: Array<{ url: string; revision: string | null }>;
};

self.skipWaiting();
clientsClaim();

cleanupOutdatedCaches();
precacheAndRoute(self.__WB_MANIFEST || []);

// NEVER cache or intercept backend API requests (auth, private voice/media, live schedules)
registerRoute(
  ({ url }) => url.pathname.startsWith("/api/"),
  new NetworkOnly()
);

// Keep React Router SPA navigation working while excluding /api/
try {
  const navHandler = createHandlerBoundToURL("/index.html");
  registerRoute(
    new NavigationRoute(navHandler, {
      denylist: [/^\/api\//],
    })
  );
} catch {
  // Dev mode may not precache index.html in __WB_MANIFEST
}

interface PushPayload {
  title?: string;
  body?: string;
  url?: string;
  tag?: string;
  icon?: string;
  badge?: string;
  requireInteraction?: boolean;
  event_id?: string | null;
  action_token?: string | null;
  actions?: Array<{ action: string; title: string }>;
}

// Display persistent interactive notification with TAKEN / I WILL TAKE / NOT TAKEN actions
self.addEventListener("push", (event: PushEvent) => {
  let payload: PushPayload = {};
  if (event.data) {
    try {
      payload = event.data.json();
    } catch {
      payload = { title: "CareBridge AI - Medicine Reminder", body: event.data.text() };
    }
  }

  const title = payload.title || "CareBridge AI - Medicine Reminder";
  const body = payload.body || "It is time to take your scheduled medicine.";
  const targetUrl = payload.url || (payload.event_id ? `/patient?event=${payload.event_id}` : "/patient");

  const defaultActions = payload.event_id
    ? [
        { action: "taken", title: "TAKEN" },
        { action: "i_will_take", title: "I WILL TAKE" },
        { action: "not_taken", title: "NOT TAKEN" },
      ]
    : [];

  const options: NotificationOptions & {
    vibrate?: number[];
    renotify?: boolean;
    actions?: Array<{ action: string; title: string }>;
  } = {
    body,
    icon: payload.icon || "/icons/pwa-192x192.png",
    badge: payload.badge || "/icons/pwa-192x192.png",
    tag: payload.tag || (payload.event_id ? `med-${payload.event_id}` : "carebridge-reminder"),
    requireInteraction: true, // Persistent until user responds or dismisses
    renotify: true,
    vibrate: [200, 100, 200],
    actions: payload.actions && payload.actions.length > 0 ? payload.actions : defaultActions,
    data: {
      url: targetUrl,
      event_id: payload.event_id || null,
      action_token: payload.action_token || null,
    },
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

async function focusOrOpen(url: string) {
  const clientList = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  for (const client of clientList) {
    if ("focus" in client) {
      await client.focus();
      if ("navigate" in client) {
        await (client as WindowClient).navigate(url).catch(() => {});
      }
      return;
    }
  }
  await self.clients.openWindow(url);
}

// Handle button clicks (TAKEN / I WILL TAKE / NOT TAKEN) or notification body tap
self.addEventListener("notificationclick", (event: NotificationEvent) => {
  event.notification.close();

  const data = (event.notification.data || {}) as {
    url?: string;
    event_id?: string | null;
    action_token?: string | null;
  };
  const clickedAction = event.action; // "taken" | "i_will_take" | "not_taken" | ""
  const fallbackUrl = data.url || (data.event_id ? `/patient?event=${data.event_id}` : "/patient");

  // If browser lacks action buttons or user tapped notification body, open patient dashboard with all 3 buttons
  if (!clickedAction || !data.event_id || !data.action_token) {
    event.waitUntil(focusOrOpen(fallbackUrl));
    return;
  }

  // Authenticated action submission straight from Service Worker
  event.waitUntil(
    (async () => {
      try {
        const res = await fetch(`/api/reminders/events/${encodeURIComponent(data.event_id!)}/push-action`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            action: clickedAction,
            action_token: data.action_token,
          }),
        });

        let body: { confirmation_message?: string; error?: string } = {};
        try {
          body = await res.json();
        } catch {
          body = {};
        }

        if (res.ok) {
          await self.registration.showNotification("CareBridge AI", {
            body: body.confirmation_message || "Your response has been saved.",
            icon: "/icons/pwa-192x192.png",
            badge: "/icons/pwa-192x192.png",
            tag: `med-ack-${data.event_id}`,
          });
        } else if (res.status === 409) {
          await self.registration.showNotification("CareBridge AI", {
            body: body.error || "Response already recorded for this reminder.",
            icon: "/icons/pwa-192x192.png",
            tag: `med-ack-${data.event_id}`,
          });
        } else {
          // Fallback to dashboard if token expired / unauthorized
          await focusOrOpen(fallbackUrl);
        }
      } catch {
        // Offline / network error fallback: open dashboard so patient can confirm
        await focusOrOpen(fallbackUrl);
      }
    })()
  );
});
