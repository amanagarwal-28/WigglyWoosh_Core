import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Dashboard } from "@/components/Dashboard";

vi.mock("@/lib/api", () => ({
  API_URL: "http://localhost:8000",
  DEMO_PET_ID: "pet-demo-momo",
  createManualCommand: vi.fn(),
  fetchDashboard: vi.fn(async () => ({
    pet: { name: "Momo", breed: "German Shepherd", baselineHrBpm: 82 },
    devices: [{ id: "hub-demo-001", name: "Living Room Wiggly Hub", type: "hub", status: "online", isStale: false }],
    latestIntent: {
      intent_class: "Hungry",
      confidence: 0.91,
      model_name: "zooglossia-sim-audio",
      model_version: "0.1.0",
      dataset_source: "DogSpeak_Dataset",
      breed: "German Shepherd"
    },
    latestTelemetry: { hr_bpm: 86 },
    alerts: [],
    feedHistory: [],
    fusionEvents: [],
    commands: [],
    trends: { hr: [{ timestampUtc: new Date().toISOString(), value: 86 }], activity: [] }
  }))
}));

class FakeEventSource {
  onerror: (() => void) | null = null;
  addEventListener = vi.fn();
  close = vi.fn();
}

vi.stubGlobal("EventSource", FakeEventSource);

describe("Dashboard", () => {
  it("renders pet dashboard controls", async () => {
    render(<Dashboard />);
    expect(await screen.findByText("Momo Command Center")).toBeInTheDocument();
    expect(screen.getByText("Queue Dispense")).toBeInTheDocument();
    expect(screen.getByText("Living Room Wiggly Hub")).toBeInTheDocument();
    expect(screen.getByText("DogSpeak_Dataset")).toBeInTheDocument();
  });
});
