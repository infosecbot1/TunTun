import {
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import type {AdminReadViews} from "./api/owner-console-client";

type BackupPage = AdminReadViews["backups"];

export type BackupPageState = {
  page: BackupPage | null;
  cursor: string | null;
  previousCursors: (string | null)[];
  pending: boolean;
  failed: boolean;
};

export type BackupPagingClient = {
  backupPage?: (cursor?: string | null) => Promise<BackupPage>;
  isAuthenticated?: () => boolean;
  read: (key: "backups") => Promise<BackupPage>;
  sessionRevision?: () => number;
  subscribeSessionChanges?: (listener: (revision: number) => void) => () => void;
};

export type BackupPagingView = BackupPageState & {
  back: () => void;
  canBack: boolean;
  canFirst: boolean;
  canNext: boolean;
  first: () => void;
  next: () => void;
  retry: () => void;
};

type RequestIntent = {
  cursor: string | null | undefined;
  nextCursor: string | null;
  previousCursors: (string | null)[];
};

const emptyState: BackupPageState = {
  cursor: null,
  failed: false,
  page: null,
  pending: true,
  previousCursors: [],
};

export function BackupPagingController({
  authenticated,
  children,
  client,
  initialPage,
  onPageChange,
}: {
  authenticated: boolean;
  children: (view: BackupPagingView) => ReactNode;
  client: BackupPagingClient;
  initialPage?: BackupPage;
  onPageChange: () => void;
}) {
  const [state, setState] = useState<BackupPageState>(emptyState);
  const [observedSessionRevision, setObservedSessionRevision] = useState(
    () => client.sessionRevision?.() ?? 0,
  );
  const generationRef = useRef(0);
  const initialContextRef = useRef({
    authenticated,
    client,
    initialPage,
    sessionRevision: observedSessionRevision,
  });
  const initialPageAllowedRef = useRef(true);
  const retryRef = useRef<RequestIntent | null>(null);
  const onPageChangeRef = useRef(onPageChange);
  onPageChangeRef.current = onPageChange;

  const load = useCallback((intent: RequestIntent) => {
    const generation = ++generationRef.current;
    retryRef.current = intent;
    setState((current) => ({...current, failed: false, pending: true}));
    const request = client.backupPage === undefined
      ? client.read("backups")
      : client.backupPage(intent.cursor);
    void request
      .then((page) => {
        if (generation !== generationRef.current) return;
        retryRef.current = null;
        setState({
          cursor: intent.nextCursor,
          failed: false,
          page,
          pending: false,
          previousCursors: intent.previousCursors,
        });
        onPageChangeRef.current();
      })
      .catch(() => {
        if (generation !== generationRef.current) return;
        setState((current) => ({...current, failed: true, pending: false}));
      });
  }, [client]);

  useLayoutEffect(() => {
    setObservedSessionRevision(client.sessionRevision?.() ?? 0);
    return client.subscribeSessionChanges?.((revision) => {
      generationRef.current += 1;
      retryRef.current = null;
      initialPageAllowedRef.current = false;
      const currentAuthenticated = client.isAuthenticated?.() ?? authenticated;
      setState(
        currentAuthenticated
          ? emptyState
          : {...emptyState, failed: true, pending: false},
      );
      onPageChangeRef.current();
      setObservedSessionRevision(revision);
    });
  }, [authenticated, client]);

  useLayoutEffect(() => {
    generationRef.current += 1;
    retryRef.current = null;
    if (
      client !== initialContextRef.current.client ||
      authenticated !== initialContextRef.current.authenticated ||
      observedSessionRevision !== initialContextRef.current.sessionRevision
    ) {
      initialPageAllowedRef.current = false;
    }
    const useInitialPage =
      initialPageAllowedRef.current &&
      initialContextRef.current.initialPage !== undefined;
    if (useInitialPage) {
      setState({
        cursor: null,
        failed: false,
        page: initialContextRef.current.initialPage ?? null,
        pending: false,
        previousCursors: [],
      });
    } else if (client.isAuthenticated?.() ?? authenticated) {
      setState(emptyState);
      load({cursor: undefined, nextCursor: null, previousCursors: []});
    } else {
      setState({...emptyState, failed: true, pending: false});
    }
    return () => {
      generationRef.current += 1;
      retryRef.current = null;
    };
  }, [authenticated, client, load, observedSessionRevision]);

  const next = () => {
    if (
      state.pending ||
      client.backupPage === undefined ||
      state.page?.next_cursor === null ||
      state.page?.next_cursor === undefined
    ) {
      return;
    }
    load({
      cursor: state.page.next_cursor,
      nextCursor: state.page.next_cursor,
      previousCursors: [...state.previousCursors, state.cursor].slice(-32),
    });
  };
  const back = () => {
    if (state.pending || state.previousCursors.length === 0) return;
    const cursor = state.previousCursors[state.previousCursors.length - 1];
    load({
      cursor,
      nextCursor: cursor,
      previousCursors: state.previousCursors.slice(0, -1),
    });
  };
  const first = () => {
    if (state.pending || state.cursor === null) return;
    load({cursor: null, nextCursor: null, previousCursors: []});
  };
  const retry = () => {
    if (state.pending || retryRef.current === null) return;
    load(retryRef.current);
  };

  return children({
    ...state,
    back,
    canBack: !state.pending && state.previousCursors.length > 0,
    canFirst: !state.pending && state.cursor !== null,
    canNext:
      !state.pending &&
      client.backupPage !== undefined &&
      state.page?.next_cursor !== null &&
      state.page?.next_cursor !== undefined,
    first,
    next,
    retry,
  });
}
