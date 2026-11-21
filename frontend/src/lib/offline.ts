/**
 * ACC-01 : file d'attente hors-ligne (IndexedDB).
 * Chaque saisie reçoit un id_client UUID généré sur l'appareil → la synchronisation est idempotente côté API.
 */
import { api } from "./api";

export type Pending = { id_client: string; type: string; data: Record<string, unknown>; cree_le: string; erreur?: string };
const DB = "diabcare-offline";
const STORE = "mesures";

function open(): Promise<IDBDatabase> {
  return new Promise((res, rej) => {
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: "id_client" });
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
}

async function tx<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  return new Promise((res, rej) => {
    const t = db.transaction(STORE, mode);
    const req = fn(t.objectStore(STORE));
    req.onsuccess = () => res(req.result);
    req.onerror = () => rej(req.error);
  });
}

export const uuid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (+c ^ (Math.random() * 16) >> (+c / 4)).toString(16));

export async function enqueue(type: string, data: Record<string, unknown>, id_client = uuid()) {
  await tx("readwrite", (s) => s.put({ id_client, type, data, cree_le: new Date().toISOString() } as Pending));
  window.dispatchEvent(new Event("diabcare:queue"));
  return id_client;
}
export const pending = () => tx<Pending[]>("readonly", (s) => s.getAll());
const remove = (id: string) => tx("readwrite", (s) => s.delete(id));
const update = (p: Pending) => tx("readwrite", (s) => s.put(p));

let syncing = false;
export async function syncNow(): Promise<{ envoyees: number; erreurs: number }> {
  if (syncing || !navigator.onLine) return { envoyees: 0, erreurs: 0 };
  syncing = true;
  try {
    const items = await pending();
    if (!items.length) return { envoyees: 0, erreurs: 0 };
    const r = await api<{ resultats: { id_client: string; statut: string; message?: string }[] }>("/sync/mesures", {
      method: "POST",
      body: { mesures: items.map(({ id_client, type, data }) => ({ id_client, type, data })) },
    });
    let erreurs = 0;
    for (const res of r.resultats) {
      if (res.statut === "ERREUR") {
        erreurs++;
        const it = items.find((i) => i.id_client === res.id_client);
        if (it) await update({ ...it, erreur: res.message });
      } else await remove(res.id_client); // CREE ou DOUBLON : la donnée est bien en base
    }
    window.dispatchEvent(new Event("diabcare:queue"));
    window.dispatchEvent(new Event("diabcare:synced"));
    return { envoyees: r.resultats.length - erreurs, erreurs };
  } catch {
    return { envoyees: 0, erreurs: 0 };
  } finally {
    syncing = false;
  }
}
export const discard = remove;

/**
 * Enregistre une mesure : en ligne → API directe ; hors-ligne ou réseau en échec → file locale.
 * Renvoie { offline: true } si la mesure a été mise en attente.
 */
export async function saveMeasure(type: string, patientId: string, data: Record<string, unknown>) {
  const id_client = uuid();
  const body = { ...data, id_client };
  if (!navigator.onLine) {
    await enqueue(type, data, id_client);
    return { offline: true as const };
  }
  try {
    const r = await api<any>(`/patients/${patientId}/${type}`, { method: "POST", body });
    return { offline: false as const, result: r };
  } catch (e: any) {
    if (e?.code === "OFFLINE") {
      await enqueue(type, data, id_client);
      return { offline: true as const };
    }
    throw e;
  }
}
