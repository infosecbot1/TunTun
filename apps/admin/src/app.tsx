import {useEffect, useMemo, useState} from "react";

import type {paths} from "./api/generated/admin-v1";
import "./styles/global.css";

type RouteId =
  | "home"
  | "family"
  | "approvals"
  | "people-identity"
  | "memory"
  | "ai-budget"
  | "reachy-offline"
  | "privacy"
  | "privacy-access"
  | "backups"
  | "audit"
  | "system";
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

const managementResourcePaths = {
  approvals: "/api/v1/approvals",
  profiles: "/api/v1/profiles",
  memories: "/api/v1/memories",
  providers: "/api/v1/providers",
  budget: "/api/v1/budget",
  reachy: "/api/v1/reachy",
  offline: "/api/v1/offline",
  privacy: "/api/v1/privacy",
  access: "/api/v1/access",
  backups: "/api/v1/backups",
  audit: "/api/v1/audit",
} as const satisfies Record<string, keyof paths>;

type JsonGetResponse<Path extends keyof paths> =
  paths[Path] extends {
    get: {
      responses: {
        200: {content: {"application/json": infer Payload}};
      };
    };
  }
    ? Payload
    : never;

type ApiPayload<Schema> = Schema extends object ? Omit<Schema, "$defs"> : Schema;
type ManagementKey = keyof typeof managementResourcePaths;

export type ManagementViews = {
  [Key in ManagementKey]: ApiPayload<
    JsonGetResponse<(typeof managementResourcePaths)[Key]>
  >;
};

type ManagementPayload = ManagementViews[ManagementKey];

type ManagementResource<Key extends ManagementKey> = {
  data: ManagementViews[Key] | null;
  status: "loading" | "ready" | "unavailable";
};

type AnyManagementResource = {
  data: ManagementPayload | null;
  status: "loading" | "ready" | "unavailable";
};

type ManagementState = {
  [Key in ManagementKey]: ManagementResource<Key>;
};

export type AdminClient = {
  read: <Key extends ManagementKey>(
    key: Key,
    path: (typeof managementResourcePaths)[Key],
    signal: AbortSignal,
  ) => Promise<ManagementViews[Key]>;
};

type AppProps = {
  initialSnapshot?: OwnerConsoleSnapshot;
  activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
  initialManagementViews?: Partial<ManagementViews>;
  adminClient?: AdminClient;
};

const routes: Array<{id: RouteId; label: string; group: string}> = [
  {id: "home", label: "Home", group: "Home"},
  {id: "family", label: "Family + memory", group: "Family"},
  {id: "approvals", label: "Approvals", group: "Family"},
  {id: "people-identity", label: "People & identity", group: "Family"},
  {id: "memory", label: "Memory", group: "Family"},
  {id: "ai-budget", label: "AI & budget", group: "System"},
  {id: "reachy-offline", label: "Reachy & offline", group: "System"},
  {id: "privacy", label: "Privacy", group: "Privacy"},
  {id: "privacy-access", label: "Privacy & access", group: "Privacy"},
  {id: "backups", label: "Backups", group: "System"},
  {id: "audit", label: "Audit", group: "System"},
  {id: "system", label: "System", group: "System"},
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

const managementResourceKeys = Object.keys(
  managementResourcePaths,
) as ManagementKey[];
const emptyManagementViews: Partial<ManagementViews> = {};

const defaultAdminClient: AdminClient = {
  async read(key, path, signal) {
    if (typeof fetch !== "function") {
      throw new Error(`Owner API unavailable for ${key}`);
    }
    const response = await fetch(path, {
      cache: "no-store",
      credentials: "omit",
      headers: {Accept: "application/json"},
      signal,
    });
    if (!response.ok) {
      throw new Error(`Owner API unavailable for ${key}`);
    }
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      throw new Error(`Owner API unavailable for ${key}`);
    }
    return (await response.json()) as ManagementViews[typeof key];
  },
};

function createInitialManagementState(
  initialManagementViews: Partial<ManagementViews>,
): ManagementState {
  const state = {} as Record<ManagementKey, AnyManagementResource>;
  for (const key of managementResourceKeys) {
    const data = initialManagementViews[key];
    state[key] =
      data === undefined
        ? {data: null, status: "loading"}
        : {data, status: "ready"};
  }
  return state as ManagementState;
}

export function App({
  initialSnapshot,
  activatePrivacyShield,
  initialManagementViews = emptyManagementViews,
  adminClient = defaultAdminClient,
}: AppProps = {}) {
  const [route, setRoute] = useState<RouteId>(() => routeFromHash() ?? "home");
  const [snapshot, setSnapshot] = useState<OwnerConsoleSnapshot | null>(() =>
    isOwnerConsoleSnapshot(initialSnapshot) ? initialSnapshot : null,
  );
  const [management, setManagement] = useState<ManagementState>(() =>
    createInitialManagementState(initialManagementViews),
  );
  const [activationPending, setActivationPending] = useState(false);
  const [statusMessage, setStatusMessage] = useState(
    snapshot === null ? "Core not connected" : "Core evidence loaded",
  );
  const [budgetDraft, setBudgetDraft] = useState("");
  const [budgetDialogOpen, setBudgetDialogOpen] = useState(false);
  const [restoreTarget, setRestoreTarget] = useState<
    ManagementViews["backups"]["items"][number] | null
  >(null);
  const [restoreConfirmation, setRestoreConfirmation] = useState("");
  const privacyShieldActive = snapshot !== null && privacyEffectsConfirmed(snapshot);
  const canActivate =
    snapshot !== null &&
    activatePrivacyShield !== undefined &&
    !privacyShieldActive &&
    !activationPending;
  const planeFacts = useMemo(() => buildPlaneFacts(snapshot), [snapshot]);

  useEffect(() => {
    const abortController = new AbortController();
    for (const key of managementResourceKeys) {
      if (initialManagementViews[key] !== undefined) {
        continue;
      }
      void adminClient
        .read(key, managementResourcePaths[key], abortController.signal)
        .then((data) => {
          if (abortController.signal.aborted) return;
          setManagement((current) => ({
            ...current,
            [key]: {data, status: "ready"},
          }));
        })
        .catch(() => {
          if (abortController.signal.aborted) return;
          setManagement((current) => ({
            ...current,
            [key]: {data: null, status: "unavailable"},
          }));
        });
    }
    return () => abortController.abort();
  }, [adminClient, initialManagementViews]);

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
        {route === "approvals" && (
          <ApprovalsView resource={management.approvals} />
        )}
        {route === "people-identity" && (
          <PeopleIdentityView resource={management.profiles} />
        )}
        {route === "memory" && (
          <MemoryView resource={management.memories} />
        )}
        {route === "ai-budget" && (
          <AiBudgetView
            budget={management.budget}
            providers={management.providers}
            draft={budgetDraft}
            dialogOpen={budgetDialogOpen}
            onDraftChange={setBudgetDraft}
            onOpenDialog={() => setBudgetDialogOpen(true)}
            onCloseDialog={() => setBudgetDialogOpen(false)}
          />
        )}
        {route === "reachy-offline" && (
          <ReachyOfflineView
            reachy={management.reachy}
            offline={management.offline}
          />
        )}
        {route === "privacy" && (
          <PrivacyView
            active={privacyShieldActive}
          />
        )}
        {route === "privacy-access" && (
          <PrivacyAccessView
            privacy={management.privacy}
            access={management.access}
          />
        )}
        {route === "backups" && (
          <BackupsView
            resource={management.backups}
            restoreConfirmation={restoreConfirmation}
            restoreTarget={restoreTarget}
            onConfirmationChange={setRestoreConfirmation}
            onOpenRestore={(backup) => {
              setRestoreTarget(backup);
              setRestoreConfirmation("");
            }}
            onCloseRestore={() => setRestoreTarget(null)}
          />
        )}
        {route === "audit" && (
          <AuditView resource={management.audit} />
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

function ApprovalsView({
  resource,
}: {
  resource: ManagementResource<"approvals">;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Owner controls</div>
      <h2>Approvals</h2>
      <ResourceMessage resources={[resource]} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">No approval requests returned by Core.</p>
          ) : (
            resource.data.items.map((approval) => (
              <article className="management-card" key={approval.approval_id}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{approval.kind}</p>
                    <h3>{approval.summary}</h3>
                  </div>
                  <span className={`state-pill ${approval.risk}`}>{approval.risk}</span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>State</dt>
                    <dd>{approval.state}</dd>
                  </div>
                  <div>
                    <dt>Sensitivity</dt>
                    <dd>{approval.sensitivity}</dd>
                  </div>
                  <div>
                    <dt>Storage</dt>
                    <dd>{approval.storage_impact}</dd>
                  </div>
                  <div>
                    <dt>Consent</dt>
                    <dd>{approval.consent_health}</dd>
                  </div>
                </dl>
                <div className="action-row">
                  <button type="button" disabled>
                    Approve
                  </button>
                  <button type="button" disabled>
                    Reject
                  </button>
                  <span>
                    {approval.requires_step_up
                      ? "Step-up verification required"
                      : "Decision adapter unavailable"}
                  </span>
                </div>
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function PeopleIdentityView({
  resource,
}: {
  resource: ManagementResource<"profiles">;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Identity</div>
      <h2>People & identity</h2>
      <p className="muted-copy">Owner passkey plus physical Reachy presence</p>
      <div className="toolbar-row">
        <button type="button">Start face enrollment</button>
      </div>
      <ResourceMessage resources={[resource]} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-grid">
          {resource.data.profiles.length === 0 ? (
            <p className="muted-copy">No profiles returned by Core.</p>
          ) : (
            resource.data.profiles.map((profile) => (
              <article className="management-card" key={profile.profile_id}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{profile.profile_class}</p>
                    <h3>{profile.display_label}</h3>
                  </div>
                  <span className={`state-pill ${profile.consent_health}`}>
                    {profile.consent_health}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>Status</dt>
                    <dd>{profile.active ? "active" : "inactive"}</dd>
                  </div>
                  <div>
                    <dt>Updated</dt>
                    <dd>{formatTimestamp(profile.updated_at)}</dd>
                  </div>
                </dl>
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function MemoryView({resource}: {resource: ManagementResource<"memories">}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Memory</div>
      <h2>Memory</h2>
      <ResourceMessage resources={[resource]} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">No memories returned by Core.</p>
          ) : (
            resource.data.items.map((memory) => (
              <article className="management-card" key={memory.memory_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{memory.kind}</p>
                    <h3>Lifecycle record</h3>
                    <p className="record-handle">{memory.memory_handle}</p>
                  </div>
                  <span className={`state-pill ${memory.state}`}>{memory.state}</span>
                </div>
                <p className="private-row">Body hidden - subject access required</p>
                <dl className="detail-grid">
                  <div>
                    <dt>Sensitivity</dt>
                    <dd>{memorySensitivity(memory)}</dd>
                  </div>
                  <div>
                    <dt>Storage</dt>
                    <dd>{memory.storage_impact.storage_band}</dd>
                  </div>
                  <div>
                    <dt>Related count</dt>
                    <dd>{memory.count_impact.related_count_band}</dd>
                  </div>
                  <div>
                    <dt>Consent</dt>
                    <dd>{memory.consent_health.state}</dd>
                  </div>
                  <div>
                    <dt>Review</dt>
                    <dd>{formatOptionalTimestamp(memory.review_at)}</dd>
                  </div>
                  <div>
                    <dt>Expires</dt>
                    <dd>{formatOptionalTimestamp(memory.expires_at)}</dd>
                  </div>
                </dl>
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function AiBudgetView({
  budget,
  providers,
  draft,
  dialogOpen,
  onDraftChange,
  onOpenDialog,
  onCloseDialog,
}: {
  budget: ManagementResource<"budget">;
  providers: ManagementResource<"providers">;
  draft: string;
  dialogOpen: boolean;
  onDraftChange: (value: string) => void;
  onOpenDialog: () => void;
  onCloseDialog: () => void;
}) {
  const ready = budget.status === "ready" && providers.status === "ready";
  const hardLimit = budget.data?.hard_limit_micros_sgd ?? 0;
  const hardLimitDisplay = draft || microsToSgdDollars(hardLimit);
  const parsedDraft = Number(draft || microsToSgdDollars(hardLimit));
  const canStage = ready && Number.isFinite(parsedDraft) && parsedDraft > 0;

  return (
    <section className="owner-page">
      <div className="page-kicker">Providers</div>
      <h2>AI & budget</h2>
      <ResourceMessage resources={[budget, providers]} />
      {ready && budget.data !== null && providers.data !== null && (
        <div className="management-stack">
          <div className="form-strip">
            <label htmlFor="hard-limit">Hard limit</label>
            <input
              id="hard-limit"
              inputMode="decimal"
              min="0"
              step="1"
              type="number"
              value={hardLimitDisplay}
              onChange={(event) => onDraftChange(event.currentTarget.value)}
            />
            <button type="button" disabled={!canStage} onClick={onOpenDialog}>
              Save
            </button>
          </div>
          <dl className="detail-grid">
            <div>
              <dt>Month</dt>
              <dd>{budget.data.month_key}</dd>
            </div>
            <div>
              <dt>Spent</dt>
              <dd>{formatSgdMicros(budget.data.spent_micros_sgd)}</dd>
            </div>
            <div>
              <dt>Projected</dt>
              <dd>{formatSgdMicros(budget.data.projected_micros_sgd)}</dd>
            </div>
            <div>
              <dt>Pricing</dt>
              <dd>{budget.data.pricing_state}</dd>
            </div>
          </dl>
          <div className="management-grid">
            {providers.data.providers.map((provider) => (
              <article className="management-card" key={provider.provider}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{provider.availability}</p>
                    <h3>{provider.provider}</h3>
                  </div>
                  <span className={`state-pill ${provider.review.state}`}>
                    {provider.review.state}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>Enabled</dt>
                    <dd>{provider.enabled ? "yes" : "no"}</dd>
                  </div>
                  <div>
                    <dt>Pricing</dt>
                    <dd>{provider.pricing.state}</dd>
                  </div>
                  <div>
                    <dt>Routes</dt>
                    <dd>{provider.routes.length}</dd>
                  </div>
                </dl>
              </article>
            ))}
          </div>
        </div>
      )}
      {dialogOpen && (
        <div
          aria-labelledby="budget-dialog-title"
          aria-modal="true"
          className="modal-panel"
          role="dialog"
        >
          <h3 id="budget-dialog-title">Confirm AI budget for household</h3>
          <p>Server-staged action: set hard limit to {formatSgdDollars(parsedDraft)}</p>
          <div className="action-row">
            <button type="button" disabled>
              Verify passkey and save
            </button>
            <button type="button" onClick={onCloseDialog}>
              Close
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

function ReachyOfflineView({
  reachy,
  offline,
}: {
  reachy: ManagementResource<"reachy">;
  offline: ManagementResource<"offline">;
}) {
  const ready = reachy.status === "ready" && offline.status === "ready";
  return (
    <section className="owner-page">
      <div className="page-kicker">Robot safety</div>
      <h2>Reachy & offline</h2>
      <ResourceMessage resources={[reachy, offline]} />
      {ready && reachy.data !== null && offline.data !== null && (
        <div className="management-stack">
          <p className="private-row">No administrative configuration by voice</p>
          <div className="toolbar-row">
            <button
              type="button"
              disabled
            >
              Test safe gesture
            </button>
          </div>
          <dl className="detail-grid">
            <div>
              <dt>Reachy</dt>
              <dd>{reachy.data.state}</dd>
            </div>
            <div>
              <dt>Ready</dt>
              <dd>{reachy.data.ready ? "yes" : "no"}</dd>
            </div>
            <div>
              <dt>Offline ASR</dt>
              <dd>{offline.data.offline_asr_available ? "available" : "unavailable"}</dd>
            </div>
            <div>
              <dt>Catalog</dt>
              <dd>{offline.data.prompt_catalog_version}</dd>
            </div>
          </dl>
          <div className="management-grid">
            {offline.data.prompt_tests.map((test) => (
              <article className="management-card" key={`${test.prompt_id}-${test.language}`}>
                <h3>{test.display_text}</h3>
                <p className="muted-copy">{test.language}</p>
              </article>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function PrivacyAccessView({
  privacy,
  access,
}: {
  privacy: ManagementResource<"privacy">;
  access: ManagementResource<"access">;
}) {
  const ready = privacy.status === "ready" && access.status === "ready";
  return (
    <section className="owner-page">
      <div className="page-kicker">Privacy & access</div>
      <h2>Privacy & access</h2>
      <ResourceMessage resources={[privacy, access]} />
      {ready && privacy.data !== null && access.data !== null && (
        <div className="management-stack">
          <div className="system-list">
            <div>
              <span>Microphone capture</span>
              <strong>{privacy.data.local_authority_closed ? "blocked locally" : privacy.data.state}</strong>
            </div>
            <div>
              <span>Cloud egress</span>
              <strong>{privacy.data.edge_acknowledged ? "edge acknowledged" : "not acknowledged"}</strong>
            </div>
            <div>
              <span>Remote owner route</span>
              <strong>{access.data.access_mode}</strong>
            </div>
          </div>
          <p className="muted-copy">
            Missing acknowledgements:{" "}
            {privacy.data.missing_acknowledgements.length === 0
              ? "none"
              : privacy.data.missing_acknowledgements.join(", ")}
          </p>
        </div>
      )}
    </section>
  );
}

function BackupsView({
  resource,
  restoreTarget,
  restoreConfirmation,
  onOpenRestore,
  onCloseRestore,
  onConfirmationChange,
}: {
  resource: ManagementResource<"backups">;
  restoreTarget: ManagementViews["backups"]["items"][number] | null;
  restoreConfirmation: string;
  onOpenRestore: (backup: ManagementViews["backups"]["items"][number]) => void;
  onCloseRestore: () => void;
  onConfirmationChange: (value: string) => void;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Lifecycle</div>
      <h2>Backups</h2>
      <ResourceMessage resources={[resource]} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">No backups returned by Core.</p>
          ) : (
            resource.data.items.map((backup) => (
              <article className="management-card" key={backup.backup_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{backup.state}</p>
                    <h3>{backup.confirmation_label}</h3>
                  </div>
                  <span className={`state-pill ${backup.integrity_state}`}>
                    {backup.integrity_state}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>Size</dt>
                    <dd>{backup.size_band}</dd>
                  </div>
                  <div>
                    <dt>Chunks</dt>
                    <dd>{backup.chunk_count_band}</dd>
                  </div>
                  <div>
                    <dt>Created</dt>
                    <dd>{formatTimestamp(backup.created_at)}</dd>
                  </div>
                </dl>
                <div className="action-row">
                  <button type="button" onClick={() => onOpenRestore(backup)}>
                    Restore {backup.confirmation_label}
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      )}
      {restoreTarget !== null && (
        <div
          aria-labelledby="restore-dialog-title"
          aria-modal="true"
          className="modal-panel"
          role="dialog"
        >
          <h3 id="restore-dialog-title">Confirm restore</h3>
          <label htmlFor="restore-confirmation">
            Type {restoreTarget.confirmation_label}
          </label>
          <input
            id="restore-confirmation"
            value={restoreConfirmation}
            onChange={(event) => onConfirmationChange(event.currentTarget.value)}
          />
          <div className="action-row">
            <button
              type="button"
              disabled
            >
              Verify passkey and restore
            </button>
            <button type="button" onClick={onCloseRestore}>
              Close
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

function AuditView({resource}: {resource: ManagementResource<"audit">}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">Lifecycle</div>
      <h2>Audit</h2>
      <div className="toolbar-row">
        <button type="button" disabled>
          Verify chain
        </button>
      </div>
      <ResourceMessage resources={[resource]} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">No audit events returned by Core.</p>
          ) : (
            resource.data.items.map((event) => (
              <article className="management-card" key={event.audit_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{event.category}</p>
                    <h3>{event.reason_code}</h3>
                  </div>
                  <span className={`state-pill ${event.integrity_state}`}>
                    {event.integrity_state}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>Outcome</dt>
                    <dd>{event.outcome}</dd>
                  </div>
                  <div>
                    <dt>Occurred</dt>
                    <dd>{formatTimestamp(event.occurred_at)}</dd>
                  </div>
                  <div>
                    <dt>Hash</dt>
                    <dd>{event.public_hash_hex.slice(0, 12)}</dd>
                  </div>
                </dl>
              </article>
            ))
          )}
        </div>
      )}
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

function ResourceMessage({
  resources,
}: {
  resources: Array<{data: unknown; status: "loading" | "ready" | "unavailable"}>;
}) {
  if (resources.some(({status}) => status === "unavailable")) {
    return (
      <p className="unavailable-state" role="alert">
        Owner API unavailable
      </p>
    );
  }
  if (resources.some(({status}) => status === "loading")) {
    return (
      <p className="muted-copy" role="status">
        Loading owner API
      </p>
    );
  }
  return null;
}

function memorySensitivity(
  memory: ManagementViews["memories"]["items"][number],
): string {
  return "sensitivity_band" in memory ? memory.sensitivity_band : memory.sensitivity;
}

function formatOptionalTimestamp(value: string | null): string {
  return value === null ? "not scheduled" : formatTimestamp(value);
}

function formatTimestamp(value: string): string {
  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp) ? new Date(timestamp).toISOString() : value;
}

function microsToSgdDollars(value: number): string {
  return Number.isFinite(value) ? String(value / 1_000_000) : "";
}

function formatSgdMicros(value: number): string {
  return formatSgdDollars(value / 1_000_000);
}

function formatSgdDollars(value: number): string {
  return Number.isFinite(value) ? `S$${value.toFixed(2)}` : "S$0.00";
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
