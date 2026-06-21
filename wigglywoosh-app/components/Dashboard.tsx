"use client";

import React from "react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertTriangle, Bone, HeartPulse, Radio, RefreshCcw, Utensils } from "lucide-react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { API_URL, DEMO_PET_ID, Dashboard as DashboardData, createManualCommand, fetchDashboard } from "@/lib/api";

const statusStyles: Record<string, string> = {
  online: "bg-leaf text-white",
  offline: "bg-zinc-500 text-white",
  jam_fault: "bg-coral text-white",
  empty_hopper: "bg-amber-600 text-white"
};

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [portion, setPortion] = useState(35);
  const [busy, setBusy] = useState(false);
  const [liveState, setLiveState] = useState("connecting");

  const load = useCallback(async () => {
    try {
      const dashboard = await fetchDashboard(DEMO_PET_ID);
      setData(dashboard);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dashboard failed to load");
    }
  }, []);

  useEffect(() => {
    load();
    const poll = window.setInterval(load, 10000);
    const source = new EventSource(`${API_URL}/api/events/stream`);
    source.addEventListener("ready", () => setLiveState("live"));
    source.addEventListener("heartbeat", () => setLiveState("live"));
    ["hub_intent", "tag_telemetry", "feed_event", "feed_command"].forEach((eventName) => {
      source.addEventListener(eventName, load);
    });
    source.onerror = () => setLiveState("polling");
    return () => {
      window.clearInterval(poll);
      source.close();
    };
  }, [load]);

  const chartData = useMemo(
    () =>
      data?.trends.hr.map((point) => ({
        time: new Date(point.timestampUtc).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        hr: point.value
      })) ?? [],
    [data]
  );

  async function submitCommand() {
    setBusy(true);
    try {
      await createManualCommand(portion);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Command failed");
    } finally {
      setBusy(false);
    }
  }

  if (!data && !error) {
    return <main className="min-h-screen p-6 text-ink">Loading WigglyWoosh...</main>;
  }

  return (
    <main className="min-h-screen bg-cream text-ink">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-5 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-ink/10 pb-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-leaf">Simulated ecosystem POC</p>
            <h1 className="text-3xl font-bold">Momo Command Center</h1>
          </div>
          <button
            className="inline-flex items-center gap-2 rounded-md border border-ink/15 px-3 py-2 text-sm font-semibold hover:bg-white"
            onClick={load}
            type="button"
          >
            <RefreshCcw size={16} /> Refresh
          </button>
        </header>

        {error ? (
          <section className="rounded-md border border-coral bg-white p-4 text-coral" role="alert">
            {error}
          </section>
        ) : null}

        <section className="grid gap-4 lg:grid-cols-4">
          <Metric icon={<Bone size={20} />} label="Pet" value={data?.pet.name ?? "Momo"} detail={`${data?.pet.breed ?? "Dog"} care profile`} />
          <Metric icon={<Radio size={20} />} label="Live link" value={liveState} detail="SSE with polling fallback" />
          <Metric
            icon={<Activity size={20} />}
            label="Latest intent"
            value={data?.latestIntent?.intent_class ?? "No events"}
            detail={
              data?.latestIntent
                ? `${Math.round(data.latestIntent.confidence * 100)}% confidence - ${data.latestIntent.breed ?? "dog"}`
                : "Run a simulator scenario"
            }
          />
          <Metric
            icon={<HeartPulse size={20} />}
            label="Heart rate"
            value={data?.latestTelemetry?.hr_bpm ? `${data.latestTelemetry.hr_bpm} BPM` : "No signal"}
            detail={`Baseline ${data?.pet.baselineHrBpm ?? 82} BPM`}
          />
        </section>

        <section className="grid gap-6 lg:grid-cols-[1.4fr_0.9fr]">
          <div className="rounded-md border border-ink/10 bg-white p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">Device Health</h2>
              <span className="text-sm text-ink/60">{data?.devices.length ?? 0} devices</span>
            </div>
            <div className="grid gap-3 md:grid-cols-3">
              {data?.devices.map((device) => (
                <div key={device.id} className="rounded-md border border-ink/10 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold">{device.name}</p>
                    <span className={`rounded-full px-2 py-1 text-xs ${statusStyles[device.status] ?? statusStyles.offline}`}>
                      {device.isStale ? "stale" : device.status}
                    </span>
                  </div>
                  <p className="mt-2 text-sm text-ink/60">{device.type}</p>
                  <p className="text-sm text-ink/60">Battery: {device.battery_pct ?? "n/a"}%</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-md border border-ink/10 bg-white p-4">
            <h2 className="mb-3 text-lg font-bold">Manual Feed</h2>
            <label className="text-sm font-semibold" htmlFor="portion">
              Portion grams
            </label>
            <input
              id="portion"
              className="mt-2 w-full rounded-md border border-ink/20 px-3 py-2"
              max={150}
              min={5}
              onChange={(event) => setPortion(Number(event.target.value))}
              type="number"
              value={portion}
            />
            <button
              className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-md bg-leaf px-4 py-2 font-semibold text-white disabled:opacity-60"
              disabled={busy || portion < 5 || portion > 150}
              onClick={submitCommand}
              type="button"
            >
              <Utensils size={18} /> Queue Dispense
            </button>
            <p className="mt-2 text-sm text-ink/60">Validated range: 5g to 150g.</p>
          </div>
        </section>

        <section className="grid gap-6 lg:grid-cols-2">
          <Panel title="Model Provenance">
            {data?.latestIntent ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <Fact label="Model" value={data.latestIntent.model_name ?? "zooglossia-sim-audio"} />
                <Fact label="Version" value={data.latestIntent.model_version ?? "0.1.0"} />
                <Fact label="Dataset" value={data.latestIntent.dataset_source ?? "DogSpeak_Dataset"} />
                <Fact label="Breed Focus" value={data.latestIntent.breed ?? "German Shepherd"} />
              </div>
            ) : (
              <EmptyState text="Run an audio simulator scenario to see model provenance." />
            )}
          </Panel>

          <Panel title="Heart Rate Trend">
            <div className="h-64">
              <ResponsiveContainer height="100%" width="100%">
                <LineChart data={chartData}>
                  <XAxis dataKey="time" />
                  <YAxis domain={["dataMin - 5", "dataMax + 5"]} />
                  <Tooltip />
                  <Line dataKey="hr" stroke="#2f6f4e" strokeWidth={3} type="monotone" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel title="Alerts">
            <div className="space-y-3">
              {data?.alerts.length ? (
                data.alerts.map((alert) => (
                  <div key={alert.id} className="flex gap-3 rounded-md border border-ink/10 p-3">
                    <AlertTriangle className="mt-0.5 text-coral" size={18} />
                    <div>
                      <p className="font-semibold">{alert.alert_type}</p>
                      <p className="text-sm text-ink/70">{alert.message}</p>
                    </div>
                  </div>
                ))
              ) : (
                <EmptyState text="No active alerts yet." />
              )}
            </div>
          </Panel>
        </section>

        <section className="grid gap-6 lg:grid-cols-3">
          <Panel title="Fusion Events">
            <Timeline items={data?.fusionEvents ?? []} titleKey="event_type" bodyKey="summary" />
          </Panel>
          <Panel title="Feeding History">
            <Timeline items={data?.feedHistory ?? []} titleKey="event_type" bodyKey="status" />
          </Panel>
          <Panel title="Commands">
            <Timeline items={data?.commands ?? []} titleKey="trigger" bodyKey="status" />
          </Panel>
        </section>
      </div>
    </main>
  );
}

function Metric({ icon, label, value, detail }: { icon: React.ReactNode; label: string; value: string; detail: string }) {
  return (
    <div className="rounded-md border border-ink/10 bg-white p-4">
      <div className="mb-3 flex items-center gap-2 text-leaf">
        {icon}
        <span className="text-sm font-semibold uppercase tracking-wide">{label}</span>
      </div>
      <p className="text-2xl font-bold capitalize">{value}</p>
      <p className="mt-1 text-sm text-ink/60">{detail}</p>
    </div>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-md border border-ink/10 bg-white p-4">
      <h2 className="mb-3 text-lg font-bold">{title}</h2>
      {children}
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-ink/10 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-ink/50">{label}</p>
      <p className="mt-1 font-semibold">{value}</p>
    </div>
  );
}

function Timeline({ items, titleKey, bodyKey }: { items: Array<Record<string, any>>; titleKey: string; bodyKey: string }) {
  if (!items.length) {
    return <EmptyState text="Nothing recorded yet." />;
  }
  return (
    <div className="space-y-3">
      {items.slice(0, 6).map((item) => (
        <div key={item.id} className="border-b border-ink/10 pb-3 last:border-0">
          <p className="font-semibold capitalize">{String(item[titleKey] ?? "event").replaceAll("_", " ")}</p>
          <p className="text-sm text-ink/60">{item[bodyKey] ?? `${item.portion_g ?? ""}g`}</p>
        </div>
      ))}
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return <p className="rounded-md border border-dashed border-ink/15 p-4 text-sm text-ink/60">{text}</p>;
}
