(function (root) {
  "use strict";

  const INDEX_KEY = "blockr-performance-library-v1-index";
  const PERFORMANCE_KEY_PREFIX = "blockr-performance-v1-";
  const LEGACY_KEY = "blockr-current-show-v1";
  const MAX_STORAGE_BYTES = 4.5 * 1024 * 1024;
  const WARNING_STORAGE_BYTES = MAX_STORAGE_BYTES * 0.8;

  function clone(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function createBlankState(defaultState) {
    const state = clone(defaultState);
    if (!Array.isArray(state.formations) || state.formations.length === 0) {
      throw new Error("A blank performance needs a default formation.");
    }
    state.dancers = [];
    state.formations = [
      {
        ...state.formations[0],
        startSec: 0,
        positions: {},
      },
    ];
    return state;
  }

  function errorMessage(error) {
    return error instanceof Error ? error.message : String(error);
  }

  function storageError(error) {
    return new Error(`Browser storage failed: ${errorMessage(error)}`);
  }

  function readItem(storage, key) {
    try {
      return storage.getItem(key);
    } catch (error) {
      throw storageError(error);
    }
  }

  function readIndex(storage) {
    const serialized = readItem(storage, INDEX_KEY);
    if (serialized === null) return null;

    let index;
    try {
      index = JSON.parse(serialized);
    } catch (error) {
      throw new Error(`Performance library index is corrupt: ${errorMessage(error)}`);
    }
    if (
      !index ||
      typeof index !== "object" ||
      index.version !== 1 ||
      !Array.isArray(index.performances) ||
      (index.currentPerformanceId !== null &&
        typeof index.currentPerformanceId !== "string")
    ) {
      throw new Error("Performance library index has an invalid structure.");
    }
    return index;
  }

  function storageUsage(storage) {
    let bytes = 0;
    try {
      for (let index = 0; index < storage.length; index += 1) {
        const key = storage.key(index);
        const value = storage.getItem(key);
        if (key !== null && value !== null) bytes += 2 * (key.length + value.length);
      }
    } catch (error) {
      throw storageError(error);
    }
    return bytes;
  }

  function writeChanges(storage, changes) {
    const keys = Object.keys(changes);
    let expectedBytes = storageUsage(storage);
    for (const key of keys) {
      const oldValue = readItem(storage, key);
      if (oldValue !== null) expectedBytes -= 2 * (key.length + oldValue.length);
      const newValue = changes[key];
      if (newValue !== null) expectedBytes += 2 * (key.length + newValue.length);
    }
    if (expectedBytes > MAX_STORAGE_BYTES) {
      throw new Error("Performance library is close to the browser storage limit.");
    }

    const previousValues = new Map();
    for (const key of keys) previousValues.set(key, readItem(storage, key));
    try {
      for (const key of keys) {
        if (changes[key] === null) storage.removeItem(key);
        else storage.setItem(key, changes[key]);
      }
    } catch (error) {
      for (const [key, value] of previousValues) {
        try {
          if (value === null) storage.removeItem(key);
          else storage.setItem(key, value);
        } catch {
          // Keep the original write error; rollback is best-effort.
        }
      }
      throw storageError(error);
    }
  }

  function performanceKey(id) {
    return `${PERFORMANCE_KEY_PREFIX}${id}`;
  }

  function makeId(storage, options) {
    if (options.idFactory) return options.idFactory();
    const randomPart =
      root.crypto && typeof root.crypto.randomUUID === "function"
        ? root.crypto.randomUUID()
        : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    let id = randomPart;
    while (
      readItem(storage, performanceKey(id)) !== null
    ) {
      id = `${randomPart}-${Math.random().toString(36).slice(2)}`;
    }
    return id;
  }

  function now(options) {
    return options.now ? options.now() : new Date().toISOString();
  }

  function entryFor(performance) {
    return {
      id: performance.id,
      performanceName: performance.performanceName,
      createdAt: performance.createdAt,
      updatedAt: performance.updatedAt,
      dancerCount: Array.isArray(performance.state.dancers)
        ? performance.state.dancers.length
        : 0,
      formationCount: Array.isArray(performance.state.formations)
        ? performance.state.formations.length
        : 0,
    };
  }

  function writePerformance(storage, index, performance, makeCurrent = true) {
    const nextIndex = clone(index);
    const entry = entryFor(performance);
    const entryIndex = nextIndex.performances.findIndex(
      (item) => item.id === performance.id,
    );
    if (entryIndex === -1) nextIndex.performances.push(entry);
    else nextIndex.performances[entryIndex] = entry;
    if (makeCurrent) nextIndex.currentPerformanceId = performance.id;
    writeChanges(storage, {
      [performanceKey(performance.id)]: JSON.stringify(performance),
      [INDEX_KEY]: JSON.stringify(nextIndex),
    });
    return nextIndex;
  }

  function create(storage, index, snapshot, options = {}) {
    const timestamp = now(options);
    const state = clone(snapshot.state);
    const performance = {
      id: makeId(storage, options),
      performanceName:
        options.performanceName || state.performanceName || "Untitled performance",
      createdAt: timestamp,
      updatedAt: timestamp,
      state,
      selectedFormationIndex: Number.isInteger(snapshot.selectedFormationIndex)
        ? snapshot.selectedFormationIndex
        : 0,
    };
    performance.state.performanceName = performance.performanceName;
    return {
      index: writePerformance(storage, index, performance),
      performance,
    };
  }

  function initialize(storage, defaultSnapshot, options = {}) {
    const existingIndex = readIndex(storage);
    if (existingIndex) return existingIndex;

    const legacy = readItem(storage, LEGACY_KEY);
    if (legacy !== null) {
      let legacySnapshot;
      try {
        const saved = JSON.parse(legacy);
        if (!saved || typeof saved !== "object" || !saved.state || typeof saved.state !== "object") {
          throw new Error("Saved show has an invalid structure.");
        }
        legacySnapshot = {
          state: saved.state,
          selectedFormationIndex: saved.selectedFormationIndex,
        };
      } catch (error) {
        throw new Error(`Could not migrate the saved show: ${errorMessage(error)}`);
      }

      const created = create(
        storage,
        { version: 1, performances: [], currentPerformanceId: null },
        legacySnapshot,
        options,
      );
      try {
        storage.removeItem(LEGACY_KEY);
      } catch (error) {
        throw storageError(error);
      }
      return created.index;
    }

    return create(
      storage,
      { version: 1, performances: [], currentPerformanceId: null },
      defaultSnapshot,
      options,
    ).index;
  }

  function load(storage, id) {
    const serialized = readItem(storage, performanceKey(id));
    if (serialized === null) throw new Error("This performance is missing from browser storage.");
    let performance;
    try {
      performance = JSON.parse(serialized);
    } catch (error) {
      throw new Error(`This performance is corrupt: ${errorMessage(error)}`);
    }
    if (
      !performance ||
      typeof performance !== "object" ||
      performance.id !== id ||
      !performance.state ||
      typeof performance.state !== "object"
    ) {
      throw new Error("This performance has an invalid structure.");
    }
    return performance;
  }

  function save(storage, index, id, snapshot, options = {}) {
    const current = load(storage, id);
    const performance = {
      ...current,
      performanceName: snapshot.state.performanceName || current.performanceName,
      updatedAt: now(options),
      state: clone(snapshot.state),
      selectedFormationIndex: Number.isInteger(snapshot.selectedFormationIndex)
        ? snapshot.selectedFormationIndex
        : 0,
    };
    performance.state.performanceName = performance.performanceName;
    return {
      index: writePerformance(storage, index, performance),
      performance,
    };
  }

  function rename(storage, index, id, performanceName, options = {}) {
    const current = load(storage, id);
    current.performanceName = performanceName;
    current.state.performanceName = performanceName;
    current.updatedAt = now(options);
    return {
      index: writePerformance(storage, index, current, false),
      performance: current,
    };
  }

  function duplicate(storage, index, id, options = {}) {
    const original = load(storage, id);
    const name = options.performanceName || `${original.performanceName} copy`.slice(0, 60);
    return create(
      storage,
      index,
      {
        state: original.state,
        selectedFormationIndex: original.selectedFormationIndex,
      },
      { ...options, performanceName: name },
    );
  }

  function remove(storage, index, id) {
    const nextIndex = clone(index);
    const entryIndex = nextIndex.performances.findIndex((entry) => entry.id === id);
    if (entryIndex === -1) return nextIndex;
    nextIndex.performances.splice(entryIndex, 1);
    if (nextIndex.currentPerformanceId === id) {
      nextIndex.currentPerformanceId = nextIndex.performances[0]?.id ?? null;
    }
    writeChanges(storage, {
      [performanceKey(id)]: null,
      [INDEX_KEY]: JSON.stringify(nextIndex),
    });
    return nextIndex;
  }

  function setCurrent(storage, index, id) {
    if (!index.performances.some((entry) => entry.id === id)) {
      throw new Error("This performance is not in the library.");
    }
    const nextIndex = { ...index, currentPerformanceId: id };
    writeChanges(storage, { [INDEX_KEY]: JSON.stringify(nextIndex) });
    return nextIndex;
  }

  function getStorageStatus(storage) {
    const bytes = storageUsage(storage);
    return {
      bytes,
      limitBytes: MAX_STORAGE_BYTES,
      warning: bytes >= WARNING_STORAGE_BYTES,
    };
  }

  root.PerformanceLibrary = {
    INDEX_KEY,
    LEGACY_KEY,
    MAX_STORAGE_BYTES,
    createBlankState,
    create,
    duplicate,
    getStorageStatus,
    initialize,
    load,
    performanceKey,
    readIndex,
    remove,
    rename,
    save,
    setCurrent,
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
