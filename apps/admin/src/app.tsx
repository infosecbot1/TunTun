import {useEffect, useMemo, useState} from "react";

import "./styles/global.css";

type RouteId = "home" | "family" | "privacy" | "system";
type PlaneTone = "ready" | "guarded" | "attention" | "blocked";

type PlaneFact = {
  label: string;
  state: string;
  detail: string;
  observedAt: string;
  validUntil: string;
  tone: PlaneTone;
};

export type OwnerConsoleSnapshot = {
  observedAt: string;
  validUntil: string;
  microphone: "wake_phrase_only" | "muted";
  reachy: "stop_all_ready" | "unavailable";
  cloud: "outbound_only" | "blocked";
  privacy: "basic_guard" | "shield_active";
  timer: "ready" | "unavailable";
  system: "lan_only" | "unavailable";
};

type AppProps = {
  initialSnapshot?: OwnerConsoleSnapshot;
  activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
};

const routes: Array<{id: RouteId; label: string}> = [
  {id: "home", label: "Home"},
  {id: "family", label: "Family + memory"},
  {id: "privacy", label: "Privacy"},
  {id: "system", label: "System"},
];

const ownerConsoleSnapshotKeys = [
  "observedAt",
  "validUntil",
  "microphone",
  "reachy",
  "cloud",
  "privacy",
  "timer",
  "system",
] as const satisfies ReadonlyArray<keyof OwnerConsoleSnapshot>;

const ownerConsoleSnapshotKeySet: ReadonlySet<PropertyKey> = new Set(
  ownerConsoleSnapshotKeys,
);
const rfc3339TimestampPattern =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/;
const maxObservedClockSkewMs = 5 * 60 * 1000;

const disconnectedFacts: PlaneFact[] = [
  ["Microphone", "No microphone evidence loaded"],
  ["Reachy", "No robot evidence loaded"],
  ["Cloud", "No route evidence loaded"],
  ["Privacy mode", "No privacy receipt loaded"],
  ["Timer", "No action evidence loaded"],
  ["System health", "No runtime evidence loaded"],
].map(([label, detail]) => ({
  label,
  state: "Not verified",
  detail,
  observedAt: "No evidence",
  validUntil: "Not applicable",
  tone: "attention",
}));

export function App({initialSnapshot, activatePrivacyShield}: AppProps = {}) {
  const [route, setRoute] = useState<RouteId>(() => routeFromHash() ?? "home");
  const [snapshot, setSnapshot] = useState<OwnerConsoleSnapshot | null>(() =>
    isOwnerConsoleSnapshot(initialSnapshot) ? initialSnapshot : null,
  );
  const [activationPending, setActivationPending] = useState(false);
  const [statusMessage, setStatusMessage] = useState(
    snapshot === null ? "Core not connected" : "Core evidence loaded",
  );
  const privacyShieldActive = snapshot !== null && privacyEffectsConfirmed(snapshot);
  const canActivate =
    snapshot !== null &&
    activatePrivacyShield !== undefined &&
    !privacyShieldActive &&
    !activationPending;
  const planeFacts = useMemo(() => buildPlaneFacts(snapshot), [snapshot]);

  useEffect(() => {
    const followHash = () => {
      const nextRoute = routeFromHash();
      if (nextRoute !== null) {
        setRoute(nextRoute);
      } else if (window.location.hash === "") {
        setRoute("home");
      }
    };
    window.addEventListener("hashchange", followHash);
    return () => window.removeEventListener("hashchange", followHash);
  }, []);

  async function handlePrivacyActivation() {
    if (!canActivate || activatePrivacyShield === undefined) {
      return;
    }
    setActivationPending(true);
    setStatusMessage("Waiting for Core to confirm Privacy Shield effects…");
    try {
      const nextSnapshot = await activatePrivacyShield();
      if (
        !isOwnerConsoleSnapshot(nextSnapshot) ||
        !privacyEffectsConfirmed(nextSnapshot)
      ) {
        setStatusMessage("Core did not confirm every Privacy Shield effect.");
        return;
      }
      setSnapshot(nextSnapshot);
      setStatusMessage("Core confirmed Privacy Shield effects.");
    } catch {
      setStatusMessage("Privacy Shield activation failed; protection is not confirmed.");
    } finally {
      setActivationPending(false);
    }
  }

  return (
    <div className="owner-console">
      <a className="skip-link" href="#owner-workspace">Skip to owner workspace</a>
      <aside className="owner-rail" aria-label="Owner console">
        <div className="brand-lockup">
          <span className="brand-mark" aria-hidden="true">T</span>
          <div>
            <p className="eyebrow">Local beta</p>
            <h1>Tuntun owner console</h1>
          </div>
        </div>

        <nav className="route-list" aria-label="Owner console">
          {routes.map((item) => (
            <a
              key={item.id}
              className="route-button"
              href={`#/${item.id}`}
              aria-current={route === item.id ? "page" : undefined}
              onClick={() => setRoute(item.id)}
            >
              {item.label}
            </a>
          ))}
        </nav>

        <PrivacyShieldControl
          active={privacyShieldActive}
          connected={snapshot !== null}
          pending={activationPending}
          onActivate={handlePrivacyActivation}
        />
      </aside>

      <main className="owner-workspace" id="owner-workspace" tabIndex={-1}>
        <p className="connection-status" role="status" aria-live="polite">
          {statusMessage}
        </p>
        <PlaneLedger facts={planeFacts} />
        {route === "home" && (
          <HomeView connected={snapshot !== null} privacyShieldActive={privacyShieldActive} />
        )}
        {route === "family" && <FamilyMemoryView />}
        {route === "privacy" && (
          <PrivacyView
            active={privacyShieldActive}
          />
        )}
        {route === "system" && <SystemView connected={snapshot !== null} />}
      </main>
    </div>
  );
}

function routeFromHash(): RouteId | null {
  const candidate = window.location.hash.replace(/^#\/?/, "");
  return routes.some(({id}) => id === candidate) ? (candidate as RouteId) : null;
}

function buildPlaneFacts(snapshot: OwnerConsoleSnapshot | null): PlaneFact[] {
  if (snapshot === null) {
    return disconnectedFacts;
  }
  const shieldActive = privacyEffectsConfirmed(snapshot);
  return [
    {
      label: "Microphone",
      state: snapshot.microphone === "muted" ? "Muted" : "Wake phrase only",
      detail: "Status reported by Tuntun Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.microphone === "muted" ? "blocked" : "guarded",
    },
    {
      label: "Reachy",
      state: snapshot.reachy === "stop_all_ready" ? "Stop-all ready" : "Unavailable",
      detail: "Health and cleanup capability reported by Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.reachy === "stop_all_ready" ? "ready" : "attention",
    },
    {
      label: "Cloud",
      state: snapshot.cloud === "blocked" ? "Cloud route blocked" : "Outbound only",
      detail: "Provider route reported by Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.cloud === "blocked" ? "blocked" : "guarded",
    },
    {
      label: "Privacy mode",
      state: shieldActive ? "Privacy Shield active" : "Basic guard",
      detail:
        snapshot.privacy === "shield_active" && !shieldActive
          ? "Core evidence is incomplete; shield is not confirmed"
          : "Privacy effects reported by Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: shieldActive ? "blocked" : "attention",
    },
    {
      label: "Timer",
      state: snapshot.timer === "ready" ? "Local actions ready" : "Unavailable",
      detail: "Action execution state reported by Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.timer === "ready" ? "ready" : "attention",
    },
    {
      label: "System health",
      state: snapshot.system === "lan_only" ? "LAN-only beta" : "Unavailable",
      detail: "Runtime boundary reported by Core",
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.system === "lan_only" ? "guarded" : "attention",
    },
  ];
}

function PlaneLedger({facts}: {facts: PlaneFact[]}) {
  return (
    <section className="plane-ledger" aria-label="Phase 1 status ledger">
      {facts.map((fact) => (
        <article className={`plane-fact ${fact.tone}`} key={fact.label}>
          <div>
            <h2>{fact.label}</h2>
            <p>{fact.state}</p>
          </div>
          <dl>
            <div>
              <dt>Seen</dt>
              <dd>{fact.observedAt}</dd>
            </div>
            <div>
              <dt>Valid</dt>
              <dd>{fact.validUntil}</dd>
            </div>
          </dl>
          <span>{fact.detail}</span>
        </article>
      ))}
    </section>
  );
}

function PrivacyShieldControl({
  active,
  connected,
  pending,
  onActivate,
}: {
  active: boolean;
  connected: boolean;
  pending: boolean;
  onActivate: () => void;
}) {
  return (
    <section className="privacy-control" aria-label="Privacy Shield control">
      <p>{active ? "Privacy Shield active" : "Privacy Shield not confirmed"}</p>
      <button
        type="button"
        onClick={onActivate}
        disabled={!connected || active || pending}
      >
        {privacyButtonLabel({active, connected, pending})}
      </button>
    </section>
  );
}

function privacyButtonLabel({
  active,
  connected,
  pending,
}: {
  active: boolean;
  connected: boolean;
  pending: boolean;
}) {
  if (!connected) return "Connect Core to activate";
  if (active) return "Shield already active";
  if (pending) return "Activating…";
  return "Activate Privacy Shield";
}

function HomeView({
  connected,
  privacyShieldActive,
}: {
  connected: boolean;
  privacyShieldActive: boolean;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Phase 1</div>
      <h2>Home</h2>
      <div className="home-grid">
        <article>
          <h3>Reachy Mini Wireless</h3>
          <p>{connected ? "Readiness is sourced from Core above." : "Commissioning evidence is not loaded."}</p>
        </article>
        <article>
          <h3>Conversation loop</h3>
          <p>{connected ? "Runtime state is sourced from Core." : "Conversation state is not verified in preview mode."}</p>
        </article>
        <article>
          <h3>Privacy posture</h3>
          <p>{privacyShieldActive ? "Core confirms microphone mute and cloud block." : "Privacy Shield is not confirmed."}</p>
        </article>
      </div>
    </section>
  );
}

function FamilyMemoryView() {
  return (
    <section className="owner-page">
      <div className="page-kicker">Family + memory</div>
      <h2>Family + memory</h2>
      <p className="muted-copy">No profile data loaded</p>
      <div className="family-layout">
        <article>
          <h3>Example profile structure</h3>
          <ul className="profile-list">
            <li><span>Owner</span><strong>Adult profile</strong></li>
            <li><span>Family member</span><strong>Adult profile</strong></li>
            <li><span>Child profile</span><strong>Guarded learner</strong></li>
            <li><span>Young child profile</span><strong>Guarded learner</strong></li>
          </ul>
        </article>
        <article>
          <h3>Memory review</h3>
          <p className="private-row">Content unavailable — subject access required</p>
          <p className="muted-copy">Pending memories stay proposals until approved.</p>
        </article>
      </div>
    </section>
  );
}

function PrivacyView({
  active,
}: {
  active: boolean;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Privacy</div>
      <h2>Privacy</h2>
      <div className="privacy-panel">
        <h3>{active ? "Privacy Shield active" : "Privacy Shield not confirmed"}</h3>
        <p>
          {active
            ? "Core confirms microphone mute and cloud route block."
            : "Activation requires an authenticated Core response."}
        </p>
      </div>
    </section>
  );
}

function SystemView({connected}: {connected: boolean}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">System</div>
      <h2>System</h2>
      <p className="muted-copy">
        {connected ? "Values below are confirmed by Core." : "Expected deployment shape — not runtime evidence."}
      </p>
      <div className="system-list">
        <div><span>Core Mac</span><strong>{connected ? "Local service host" : "Not verified"}</strong></div>
        <div><span>Storage</span><strong>{connected ? "Core-reported mode" : "Not verified"}</strong></div>
        <div><span>Router boundary</span><strong>{connected ? "LAN-only" : "Not verified"}</strong></div>
        <div><span>Reachy safety</span><strong>{connected ? "Core-reported state" : "Not verified"}</strong></div>
      </div>
    </section>
  );
}

function privacyEffectsConfirmed(snapshot: OwnerConsoleSnapshot): boolean {
  return (
    snapshot.privacy === "shield_active" &&
    snapshot.microphone === "muted" &&
    snapshot.cloud === "blocked"
  );
}

function isOwnerConsoleSnapshot(value: unknown): value is OwnerConsoleSnapshot {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return (
    hasExactOwnerConsoleSnapshotKeys(candidate) &&
    hasValidEvidenceWindow(candidate.observedAt, candidate.validUntil) &&
    (candidate.microphone === "wake_phrase_only" || candidate.microphone === "muted") &&
    (candidate.reachy === "stop_all_ready" || candidate.reachy === "unavailable") &&
    (candidate.cloud === "outbound_only" || candidate.cloud === "blocked") &&
    (candidate.privacy === "basic_guard" || candidate.privacy === "shield_active") &&
    (candidate.timer === "ready" || candidate.timer === "unavailable") &&
    (candidate.system === "lan_only" || candidate.system === "unavailable")
  );
}

function hasExactOwnerConsoleSnapshotKeys(candidate: Record<string, unknown>): boolean {
  const keys = Reflect.ownKeys(candidate);
  return (
    keys.length === ownerConsoleSnapshotKeys.length &&
    keys.every((key) => ownerConsoleSnapshotKeySet.has(key))
  );
}

function hasValidEvidenceWindow(
  observedAt: unknown,
  validUntil: unknown,
): boolean {
  const observedAtMs = parseRfc3339Timestamp(observedAt);
  const validUntilMs = parseRfc3339Timestamp(validUntil);
  if (observedAtMs === null || validUntilMs === null) return false;

  const now = Date.now();
  return (
    validUntilMs > observedAtMs &&
    observedAtMs <= now + maxObservedClockSkewMs &&
    validUntilMs > now
  );
}

function parseRfc3339Timestamp(value: unknown): number | null {
  if (!safeEvidenceText(value)) return null;
  const match = rfc3339TimestampPattern.exec(value);
  if (match === null) return null;

  const [, yearText, monthText, dayText, hourText, minuteText, secondText] =
    match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const hour = Number(hourText);
  const minute = Number(minuteText);
  const second = Number(secondText);

  if (month < 1 || month > 12) return null;
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate();
  if (day < 1 || day > daysInMonth) return null;
  if (hour > 23 || minute > 59 || second > 59) return null;

  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp) ? timestamp : null;
}

function safeEvidenceText(value: unknown): value is string {
  if (typeof value !== "string" || value.length < 1 || value.length > 128) {
    return false;
  }
  return Array.from(value).every((character) => {
    const codePoint = character.codePointAt(0);
    return codePoint !== undefined && codePoint >= 0x20 && codePoint !== 0x7F;
  });
}
