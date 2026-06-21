export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const DEMO_PET_ID = process.env.NEXT_PUBLIC_DEMO_PET_ID || "pet-demo-momo";

export type Dashboard = {
  pet: Record<string, any>;
  devices: Array<Record<string, any>>;
  latestIntent: Record<string, any> | null;
  latestTelemetry: Record<string, any> | null;
  alerts: Array<Record<string, any>>;
  feedHistory: Array<Record<string, any>>;
  fusionEvents: Array<Record<string, any>>;
  commands: Array<Record<string, any>>;
  trends: {
    hr: Array<{ timestampUtc: string; value: number }>;
    activity: Array<{ timestampUtc: string; value: string }>;
  };
};

export async function fetchDashboard(petId = DEMO_PET_ID): Promise<Dashboard> {
  const response = await fetch(`${API_URL}/api/pets/${petId}/dashboard`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Dashboard request failed: ${response.status}`);
  }
  return response.json();
}

export async function createManualCommand(portionG: number, petId = DEMO_PET_ID) {
  const response = await fetch(`${API_URL}/api/feed/commands`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ petId, portionG, trigger: "manual" })
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "Unable to create feed command");
  }
  return response.json();
}
