/**
 * Zero-dependency W3C Community Protocol `context-request` Provider & Consumer
 * for Latter Studio `LitElement` feature islands (`D-111`).
 */

import type { ReactiveController, ReactiveControllerHost } from "./lit.js";

export type StudioContext<T> = symbol & { readonly __contextType?: T };

export function createContext<T>(description: string): StudioContext<T> {
  return Symbol(description) as StudioContext<T>;
}

type ContextCallback<T> = (value: T, unsubscribe?: () => void) => void;

export class ContextRequestEvent<T> extends Event {
  readonly context: StudioContext<T>;
  readonly callback: ContextCallback<T>;
  readonly subscribe: boolean;

  constructor(
    context: StudioContext<T>,
    callback: ContextCallback<T>,
    subscribe = true,
  ) {
    super("context-request", { bubbles: true, composed: true });
    this.context = context;
    this.callback = callback;
    this.subscribe = subscribe;
  }
}

export class ContextProvider<T> implements ReactiveController {
  private readonly host: ReactiveControllerHost & EventTarget;
  private readonly context: StudioContext<T>;
  private value: T;
  private readonly subscriptions = new Set<ContextCallback<T>>();

  private readonly onContextRequest = (ev: Event): void => {
    const req = ev as ContextRequestEvent<T>;
    if (req.context !== this.context) return;
    req.stopPropagation();
    if (req.subscribe) {
      this.subscriptions.add(req.callback);
      req.callback(this.value, () => {
        this.subscriptions.delete(req.callback);
      });
    } else {
      req.callback(this.value);
    }
  };

  constructor(
    host: ReactiveControllerHost & EventTarget,
    context: StudioContext<T>,
    initialValue: T,
  ) {
    this.host = host;
    this.context = context;
    this.value = initialValue;
    this.host.addController(this);
  }

  setValue(next: T): void {
    if (Object.is(this.value, next)) return;
    this.value = next;
    for (const cb of this.subscriptions) {
      cb(this.value);
    }
  }

  hostConnected(): void {
    this.host.addEventListener("context-request", this.onContextRequest);
  }

  hostDisconnected(): void {
    this.host.removeEventListener("context-request", this.onContextRequest);
    this.subscriptions.clear();
  }
}

export class ContextConsumer<T> implements ReactiveController {
  private readonly host: ReactiveControllerHost & EventTarget;
  private readonly context: StudioContext<T>;
  private readonly onValue: ((value: T) => void) | undefined;
  private unsubscribe: (() => void) | undefined;
  value: T | undefined;

  constructor(
    host: ReactiveControllerHost & EventTarget,
    context: StudioContext<T>,
    onValue?: (value: T) => void,
  ) {
    this.host = host;
    this.context = context;
    this.onValue = onValue;
    this.host.addController(this);
  }

  hostConnected(): void {
    this.unsubscribe?.();
    this.unsubscribe = undefined;
    this.host.dispatchEvent(
      new ContextRequestEvent<T>(
        this.context,
        (next, unsub) => {
          if (this.unsubscribe && this.unsubscribe !== unsub) {
            this.unsubscribe();
          }
          this.unsubscribe = unsub;
          this.value = next;
          this.onValue?.(next);
          this.host.requestUpdate();
        },
        true,
      ),
    );
  }

  hostDisconnected(): void {
    this.unsubscribe?.();
    this.unsubscribe = undefined;
  }
}
