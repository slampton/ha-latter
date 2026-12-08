/**
 * Wave 6 Studio TypeScript unit tests covering:
 * - L2-2: System Photo Library-only upload contract (no scope/subentry_id/device_slug)
 * - L4-1..L4-4: Photo library & picker pagination, crop sync, collection delete filter reset,
 *   media-import modal state cleanup, and camera config orphan pruning in Studio.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { StudioWsClient } from "../../src/api/ws-client.js";
import type { ReactiveController, ReactiveControllerHost } from "../../src/lib/lit.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import {
  emptyMediaImportModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  openPhotoPickerModalOp,
  requestDeletePhotoCollectionOp,
  uploadAllStagedPhotosOp,
} from "../../src/state/photo-ops.js";
import { StudioStore } from "../../src/state/store.js";
import type {
  HomeAssistant,
  PhotoItem,
  StudioStatePayload,
  SystemDeviceEntry,
} from "../../src/types.js";
import { computeCropSourceRect, DEFAULT_PHOTO_CROP, normalizePhotoCrop } from "../../src/utils/crop-math.js";

class MockHost implements ReactiveControllerHost {
  updateCount = 0;
  readonly updateComplete = Promise.resolve(true);
  addController(_controller: ReactiveController): void {}
  removeController(_controller: ReactiveController): void {}
  requestUpdate(): void {
    this.updateCount += 1;
  }
}

function makePhoto(id: string, name: string, collections: string[] = []): PhotoItem {
  return {
    id,
    name,
    kind: "uploaded",
    source_kind: "upload",
    deletable: true,
    collections,
    width: 800,
    height: 600,
    crop: { x: 0.5, y: 0.5, zoom: 1 },
    thumb_url: `/api/latter/wallpaper/system?src=${id}&w=240&h=240&mode=thumb&sig=ok`,
    orig_url: `/api/latter/wallpaper/system?src=${id}&w=1200&h=1200&mode=original&sig=ok`,
  };
}

function createWave6Store(): { store: StudioStore; wsCalls: Array<Record<string, unknown>> } {
  const host = new MockHost();
  const store = new StudioStore(host as unknown as ReactiveControllerHost & HTMLElement);
  const wsCalls: Array<Record<string, unknown>> = [];
  const dev: SystemDeviceEntry = {
    subentry_id: "sub_desk",
    device_slug: "desk",
    title: "Desk",
    online: true,
    has_display: true,
    is_ble_tag: false,
    config_rev: 2,
    screen_w: 466,
    screen_h: 466,
    screen_shape: "circle",
  } as unknown as SystemDeviceEntry;

  const state: StudioStatePayload = {
    studio_rev: STUDIO_REV,
    system: {
      system_config_rev: 1,
      min_firmware_core_rev: 2026120703,
      studio_rev: STUDIO_REV,
      settings: {},
    },
    devices: [dev],
    device: {
      subentry_id: "sub_desk",
      device_slug: "desk",
      title: "Desk",
      config_rev: 2,
      settings: {
        wallpaper_mode: "single",
        wallpaper_source: "photo:p1",
      },
      capabilities: {
        has_display: true,
        screen_w: 466,
        screen_h: 466,
        screen_shape: "circle",
      },
    },
    system_wallpapers: [
      makePhoto("photo:p1", "Sunset", ["col_trips"]),
      makePhoto("photo:p2", "Mountains", ["col_trips"]),
      makePhoto("photo:p3", "Ocean", []),
    ],
    photo_collections: [
      { id: "col_trips", name: "Trips", count: 2 },
    ],
  } as unknown as StudioStatePayload;

  store.ws.setHass({
    auth: {
      data: { access_token: "tok_test" },
      expired: false,
      async refreshAccessToken() {},
    },
    async callWS(msg: Record<string, unknown>) {
      wsCalls.push(msg);
      return state;
    },
  } as unknown as HomeAssistant);
  store.ingestPayload(state, false);
  return { store, wsCalls };
}

describe("Wave 6 Studio Media, Pagination, & Upload Contract", () => {
  it("keeps STUDIO_REV at 62 and initializes modal pagination/crop defaults cleanly", () => {
    assert.equal(STUDIO_REV, 62);
    const picker = emptyPhotoPickerModalState();
    assert.equal(picker.page, 1);
    assert.equal(picker.open, false);

    const upload = emptyPhotoUploadModalState();
    assert.equal(upload.open, false);
    assert.deepEqual(upload.files, []);
    assert.equal(upload.totalCount, 0);

    const mediaImport = emptyMediaImportModalState();
    assert.equal(mediaImport.open, false);
    assert.deepEqual(mediaImport.selectedPaths, []);
  });

  it("L2-2: uploadWallpaperMultipart sends only System Photo Library FormData fields", async () => {
    const sentForms: Array<Record<string, unknown>> = [];
    const origXhr = (globalThis as Record<string, unknown>).XMLHttpRequest;

    class StubXHR {
      status = 200;
      response: unknown = { ok: true, photo_id: "photo:new1" };
      responseType = "";
      upload: { onprogress?: (ev: { lengthComputable: boolean; loaded: number; total: number }) => void } = {};
      onload?: () => void;
      onerror?: () => void;
      open(_method: string, _url: string): void {}
      setRequestHeader(_k: string, _v: string): void {}
      send(form: FormData): void {
        const snapshot: Record<string, unknown> = {};
        for (const [k, v] of form.entries()) {
          snapshot[k] = typeof v === "string" ? v : `[File:${v.name}]`;
        }
        sentForms.push(snapshot);
        this.onload?.();
      }
    }

    (globalThis as Record<string, unknown>).XMLHttpRequest = StubXHR;
    try {
      const client = new StudioWsClient(() => {});
      client.setHass({
        auth: {
          data: { access_token: "tok_ok" },
          expired: false,
          async refreshAccessToken() {},
        },
        async callWS() {
          throw new Error("unexpected WS call");
        },
      } as unknown as HomeAssistant);

      const file = new File([new Uint8Array([0xff, 0xd8, 0xff])], "beach.jpg", {
        type: "image/jpeg",
      });
      const res = await client.uploadWallpaperMultipart({
        file,
        name: "Beach Day",
        collectionId: "col_trips",
        crop: { x: 0.25, y: 0.75, zoom: 1.5 },
      });
      assert.equal(res.ok, true);
      assert.equal(sentForms.length, 1);
      const form = sentForms[0];
      assert.ok(form);
      assert.equal("scope" in form, false);
      assert.equal("subentry_id" in form, false);
      assert.equal("device_slug" in form, false);
      assert.equal(form.name, "Beach Day");
      assert.equal(form.collection_id, "col_trips");
      assert.equal(form.crop_x, "0.25");
      assert.equal(form.crop_y, "0.75");
      assert.equal(form.crop_zoom, "1.5");
    } finally {
      (globalThis as Record<string, unknown>).XMLHttpRequest = origXhr;
    }
  });

  it("L4-2: opening photo picker initializes page=1 and deleting active collection resets filter + page", async () => {
    const { store, wsCalls } = createWave6Store();
    openPhotoPickerModalOp(store, "wallpaper");
    assert.equal(store.photoPickerModal.open, true);
    assert.equal(store.photoPickerModal.page, 1);

    // Deleting the currently-filtered collection resets filter to __all__ and page to 1
    store.photosFilterCollection = "col_trips";
    store.photosPage = 3;
    requestDeletePhotoCollectionOp(store, "col_trips", "Trips");
    assert.equal(store.confirmModal.open, true);
    await store.tools.runConfirmedAction();

    assert.equal(store.photosFilterCollection, "__all__");
    assert.equal(store.photosPage, 1);
    assert.equal(wsCalls.length, 1);
    const firstCall = wsCalls[0];
    assert.ok(firstCall);
    assert.equal(firstCall.command, "delete_photo_collection");
  });

  it("L4-1: crop math clamps focal point and zoom strictly inside source bounds", () => {
    const crop = normalizePhotoCrop({ x: 5, y: -2, zoom: 99 });
    assert.deepEqual(crop, { x: 1, y: 0, zoom: 3 });

    const rect = computeCropSourceRect(1600, 900, 466, 466, DEFAULT_PHOTO_CROP);
    assert.equal(rect.sh, 900);
    assert.equal(rect.sw, 900);
    assert.equal(rect.sx, 350);
    assert.equal(rect.sy, 0);
  });

  it("preserves initial batch totalCount in PhotoUploadModalState across multi-file upload", async () => {
    const { store } = createWave6Store();
    const observedTotals: number[] = [];
    store.ws.uploadWallpaperMultipart = async (opts) => {
      observedTotals.push(store.photoUploadModal.totalCount);
      return {
        ok: true,
        photo_id: `photo:${opts.name}`,
        system_wallpapers: store.state!.system_wallpapers,
      };
    };

    const mkFile = (name: string) => ({
      id: `f_${name}`,
      file: new Blob(["img"], { type: "image/jpeg" }) as unknown as File,
      objectUrl: "",
      name,
      width: 800,
      height: 600,
      crop: { ...DEFAULT_PHOTO_CROP },
    });
    store.photoUploadModal = {
      ...emptyPhotoUploadModalState(),
      open: true,
      files: [mkFile("One"), mkFile("Two")],
    };

    await uploadAllStagedPhotosOp(store);
    assert.deepEqual(observedTotals, [2, 2]);
    assert.equal(store.photoUploadModal.open, false);
    assert.equal(store.photoUploadModal.totalCount, 0);
  });
});
