"use client";

import { ChangeEvent, FormEvent, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Play,
  Search,
  Upload
} from "lucide-react";
import { API_BASE, fetchJson, runReconciliation, uploadTrades } from "@/lib/api";

type Summary = {
  total_trades: number;
  matched_percent: number;
  open_exceptions: number;
  resolved_exceptions: number;
  failed_trades: number;
  trade_volume: string | number;
  exception_categories: { exception_type: string; count: number }[];
};

type Trade = {
  id: number;
  source: string;
  trade_id: string;
  isin: string;
  portfolio: string;
  quantity: string;
  price: string;
  currency: string;
  counterparty: string;
  status: string;
};

type TradeException = {
  id: number;
  trade_id: string;
  paired_trade_id?: string;
  exception_type: string;
  description: string;
  priority: string;
  status: string;
  confidence?: string;
};

const defaultSummary: Summary = {
  total_trades: 0,
  matched_percent: 0,
  open_exceptions: 0,
  resolved_exceptions: 0,
  failed_trades: 0,
  trade_volume: 0,
  exception_categories: []
};

export default function Home() {
  const [summary, setSummary] = useState<Summary>(defaultSummary);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [exceptions, setExceptions] = useState<TradeException[]>([]);
  const [search, setSearch] = useState("");
  const [internalFile, setInternalFile] = useState<File | null>(null);
  const [custodianFile, setCustodianFile] = useState<File | null>(null);
  const [batchId, setBatchId] = useState<number | undefined>();
  const [message, setMessage] = useState("Ready for today's reconciliation.");
  const [isBusy, setIsBusy] = useState(false);

  const reportQuery = batchId ? `?batch=${batchId}&format=` : "?format=";

  async function refresh(nextSearch = search) {
    const [summaryData, tradeData, exceptionData] = await Promise.all([
      fetchJson<Summary>(`/dashboard/summary/${batchId ? `?batch=${batchId}` : ""}`),
      fetchJson<{ results: Trade[] }>(`/trades/?search=${encodeURIComponent(nextSearch)}${batchId ? `&batch=${batchId}` : ""}`),
      fetchJson<{ results: TradeException[] }>("/exceptions/")
    ]);
    setSummary(summaryData);
    setTrades(tradeData.results ?? []);
    setExceptions(exceptionData.results ?? []);
  }

  useEffect(() => {
    refresh().catch(() => setMessage("Start the backend on port 8000 to load live data."));
  }, [batchId]);

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!internalFile || !custodianFile) {
      setMessage("Choose both Internal and Custodian CSV files.");
      return;
    }
    setIsBusy(true);
    try {
      const imported = await uploadTrades(internalFile, custodianFile, "Daily reconciliation");
      setBatchId(imported.batch.id);
      await runReconciliation(imported.batch.id);
      setMessage(`Imported and reconciled batch ${imported.batch.id}.`);
      await refresh("");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleRun() {
    setIsBusy(true);
    try {
      const run = await runReconciliation(batchId);
      setMessage(`Reconciliation run ${run.id} completed.`);
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Run failed.");
    } finally {
      setIsBusy(false);
    }
  }

  function handleSearch(event: ChangeEvent<HTMLInputElement>) {
    const value = event.target.value;
    setSearch(value);
    refresh(value).catch(() => undefined);
  }

  const topCategories = useMemo(() => summary.exception_categories.slice(0, 5), [summary]);

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <FileSpreadsheet size={26} />
          <div>
            <strong>Trade Recon</strong>
            <span>Exception management</span>
          </div>
        </div>
        <nav>
          <a className="active">Dashboard</a>
          <a>Imports</a>
          <a>Exceptions</a>
          <a>Reports</a>
          <a>Audit Trail</a>
        </nav>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">Operations control</p>
            <h1>Daily trade reconciliation</h1>
          </div>
          <button className="iconButton" onClick={handleRun} disabled={isBusy} title="Run reconciliation">
            <Play size={18} />
            <span>Run</span>
          </button>
        </header>

        <section className="uploadBand">
          <form onSubmit={handleUpload}>
            <label>
              <span>Internal trades</span>
              <input type="file" accept=".csv" onChange={(event) => setInternalFile(event.target.files?.[0] ?? null)} />
            </label>
            <label>
              <span>Custodian trades</span>
              <input type="file" accept=".csv" onChange={(event) => setCustodianFile(event.target.files?.[0] ?? null)} />
            </label>
            <button type="submit" disabled={isBusy}>
              <Upload size={17} />
              <span>Upload</span>
            </button>
          </form>
          <p>{message}</p>
        </section>

        <section className="kpis">
          <Metric icon={<Activity size={20} />} label="Total Trades" value={summary.total_trades} />
          <Metric icon={<CheckCircle2 size={20} />} label="Matched %" value={`${summary.matched_percent}%`} />
          <Metric icon={<AlertTriangle size={20} />} label="Open Exceptions" value={summary.open_exceptions} />
          <Metric icon={<CheckCircle2 size={20} />} label="Resolved" value={summary.resolved_exceptions} />
          <Metric icon={<AlertTriangle size={20} />} label="Failed Trades" value={summary.failed_trades} />
          <Metric icon={<Activity size={20} />} label="Trade Volume" value={summary.trade_volume} />
        </section>

        <section className="grid">
          <div className="panel">
            <div className="panelHead">
              <h2>Exception categories</h2>
              <div className="exportLinks">
                <a href={`${API_BASE}/reports/daily/${reportQuery}csv`}>
                  <Download size={16} /> CSV
                </a>
                <a href={`${API_BASE}/reports/daily/${reportQuery}xlsx`}>
                  <Download size={16} /> Excel
                </a>
              </div>
            </div>
            <div className="bars">
              {topCategories.length === 0 ? (
                <p className="empty">No exceptions loaded.</p>
              ) : (
                topCategories.map((category) => (
                  <div className="barRow" key={category.exception_type}>
                    <span>{category.exception_type}</span>
                    <div>
                      <i style={{ width: `${Math.min(category.count * 18, 100)}%` }} />
                    </div>
                    <b>{category.count}</b>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panelHead">
              <h2>Open exceptions</h2>
            </div>
            <div className="exceptionList">
              {exceptions.slice(0, 8).map((item) => (
                <article key={item.id}>
                  <strong>{item.exception_type}</strong>
                  <span>{item.priority} · {item.status}</span>
                  <p>{item.description}</p>
                </article>
              ))}
              {exceptions.length === 0 && <p className="empty">Run reconciliation to populate exceptions.</p>}
            </div>
          </div>
        </section>

        <section className="panel">
          <div className="panelHead tableHead">
            <h2>Trade search</h2>
            <label className="searchBox">
              <Search size={17} />
              <input
                value={search}
                onChange={handleSearch}
                placeholder="Trade ID, ISIN, portfolio, counterparty"
              />
            </label>
          </div>
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Trade ID</th>
                  <th>ISIN</th>
                  <th>Portfolio</th>
                  <th>Qty</th>
                  <th>Price</th>
                  <th>Currency</th>
                  <th>Counterparty</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((trade) => (
                  <tr key={trade.id}>
                    <td>{trade.source}</td>
                    <td>{trade.trade_id}</td>
                    <td>{trade.isin}</td>
                    <td>{trade.portfolio}</td>
                    <td>{trade.quantity}</td>
                    <td>{trade.price}</td>
                    <td>{trade.currency}</td>
                    <td>{trade.counterparty}</td>
                    <td><span className={`status ${trade.status.toLowerCase()}`}>{trade.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </section>
    </main>
  );
}

function Metric({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) {
  return (
    <article className="metric">
      <div>{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  );
}
