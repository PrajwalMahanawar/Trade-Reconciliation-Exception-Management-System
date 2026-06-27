export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

export async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }
  return response.json();
}

export async function uploadTrades(internalFile: File, custodianFile: File, name: string) {
  const body = new FormData();
  body.append("internal_file", internalFile);
  body.append("custodian_file", custodianFile);
  body.append("name", name);

  const response = await fetch(`${API_BASE}/imports/`, {
    method: "POST",
    body
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function runReconciliation(batchId?: number) {
  const response = await fetch(`${API_BASE}/reconciliations/run/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ batch_id: batchId })
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}
