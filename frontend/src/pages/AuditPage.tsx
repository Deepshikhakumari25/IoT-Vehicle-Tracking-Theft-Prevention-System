import { useState } from "react";
import { api } from "../lib/api";
import { useAsyncData } from "../lib/hooks";
import { formatDateTime } from "../lib/format";
import {
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Spinner,
  buttonSecondary,
  inputClass,
} from "../components/ui";

const PAGE_SIZE = 50;

export default function AuditPage() {
  const [actionInput, setActionInput] = useState("");
  const [action, setAction] = useState("");
  const [offset, setOffset] = useState(0);

  const logs = useAsyncData(
    () => api.auditLogs({ action: action || undefined, limit: PAGE_SIZE, offset }),
    [action, offset],
  );

  const applyFilter = () => {
    setOffset(0);
    setAction(actionInput.trim());
  };

  return (
    <div className="fade-up">
      <PageHeader
        title="Audit log"
        subtitle="Security-relevant actions recorded by the backend (admin only)."
        action={
          <button className={buttonSecondary} onClick={() => void logs.reload()}>
            Refresh
          </button>
        }
      />

      <ErrorBanner message={logs.error} />

      <Card title="Filters">
        <form
          className="flex flex-wrap gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            applyFilter();
          }}
        >
          <input
            className={`${inputClass} max-w-sm`}
            placeholder="Filter by action, e.g. vehicle.control.lock"
            value={actionInput}
            onChange={(event) => setActionInput(event.target.value)}
          />
          <button type="submit" className={buttonSecondary}>
            Apply
          </button>
          {action && (
            <button
              type="button"
              className={buttonSecondary}
              onClick={() => {
                setActionInput("");
                setAction("");
                setOffset(0);
              }}
            >
              Clear
            </button>
          )}
        </form>
      </Card>

      <Card className="mt-5" title={`Entries ${offset + 1}-${offset + PAGE_SIZE}`}>
        {logs.loading && !logs.data ? (
          <div className="flex h-40 items-center justify-center">
            <Spinner label="Loading audit entries" />
          </div>
        ) : !logs.data || logs.data.length === 0 ? (
          <EmptyState
            title="No audit entries"
            description="Actions such as logins, lock/unlock commands and geofence edits appear here."
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-ink-600/50">
            <table className="w-full text-left text-xs">
              <thead className="bg-ink-800 text-[10px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-3 py-2.5">Time</th>
                  <th className="px-3 py-2.5">Action</th>
                  <th className="px-3 py-2.5">Entity</th>
                  <th className="px-3 py-2.5">User</th>
                  <th className="px-3 py-2.5">IP</th>
                  <th className="px-3 py-2.5">Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.data.map((entry) => (
                  <tr key={entry.id} className="border-t border-ink-600/30 align-top">
                    <td className="whitespace-nowrap px-3 py-2.5 text-slate-400">
                      {formatDateTime(entry.created_at)}
                    </td>
                    <td className="px-3 py-2.5 font-medium text-slate-200">{entry.action}</td>
                    <td className="px-3 py-2.5 text-slate-400">
                      {entry.entity_type}
                      {entry.entity_id ? ` #${entry.entity_id}` : ""}
                    </td>
                    <td className="px-3 py-2.5 text-slate-400">{entry.user_id ?? "system"}</td>
                    <td className="px-3 py-2.5 font-mono text-[10px] text-slate-500">
                      {entry.ip_address ?? "—"}
                    </td>
                    <td className="max-w-xs px-3 py-2.5">
                      {entry.details ? (
                        <details>
                          <summary className="cursor-pointer text-brand-400">view</summary>
                          <pre className="mt-1 max-h-40 overflow-auto rounded bg-ink-950 p-2 text-[10px] text-slate-400">
                            {JSON.stringify(entry.details, null, 2)}
                          </pre>
                        </details>
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="mt-4 flex items-center justify-between">
          <button
            className={buttonSecondary}
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
          >
            Previous
          </button>
          <span className="text-[11px] text-slate-500">Offset {offset}</span>
          <button
            className={buttonSecondary}
            disabled={!logs.data || logs.data.length < PAGE_SIZE}
            onClick={() => setOffset(offset + PAGE_SIZE)}
          >
            Next
          </button>
        </div>
      </Card>
    </div>
  );
}
