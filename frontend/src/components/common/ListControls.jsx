import React, { useState, useEffect } from "react";
import api, { downloadFile, errorMessage } from "../../services/api";
import { useAuth } from "../../context/AuthContext";

export async function firstPage(path, params = {}) {
  const { data } = await api.get(path, { params: { ...params, list_page: 1 } });
  return { ...data, path, params };
}

export function useListPage(initial) {
  const [search, setSearch] = useState("");
  const [current, setPage] = useState(1);
  const [result, setResult] = useState(null);
  const [error, fail] = useState("");
  const [field, setField] = useState("");
  const { user } = useAuth();
  const facet = Object.keys(initial.facets || {})[0];
  const values = initial.facets?.[facet] || [];
  const params = {
    ...initial.params,
    list_search: search,
    list_page: current,
    ...(field && facet ? { filter_field: facet, filter_value: field } : {}),
  };
  useEffect(() => {
    setSearch("");
    setPage(1);
    setField("");
    setResult(null);
    fail("");
  }, [initial]);
  useEffect(() => {
    if (!initial.path || (!search && !field && current === 1)) {
      setResult(null);
      return;
    }
    let live = true;
    const timer = setTimeout(
      () =>
        api
          .get(initial.path, { params })
          .then((r) => {
            if (live) {
              setResult(r.data);
              fail("");
            }
          })
          .catch((e) => {
            if (live) fail(errorMessage(e, "Could not load records"));
          }),
      180,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [initial, search, current, field]);
  const data = result || initial;
  const count = data.total || 0;
  return {
    items: data.items || [],
    count,
    search,
    current,
    pages: Math.max(1, Math.ceil(count / 15)),
    setPage,
    error,
    values,
    field,
    facet,
    filter: (v) => {
      setSearch(v);
      setPage(1);
    },
    refine: (v) => {
      setField(v);
      setPage(1);
    },
    csv:
      user?.role === "ADMIN" && initial.path
        ? () =>
            downloadFile(initial.path, "records.csv", {
              ...params,
              format: "csv",
            }).catch(() => fail("Export failed"))
        : null,
  };
}

export default function ListControls({ list, label = "Search records" }) {
  const control =
    "rounded border border-slate-300 bg-white px-3 py-1.5 text-xs disabled:opacity-50";
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2">
      <input
        className={control}
        placeholder={label}
        aria-label={label}
        value={list.search}
        onChange={(e) => list.filter(e.target.value)}
      />
      {list.values.length > 0 && (
        <select
          aria-label="Filter"
          className={control}
          value={list.field}
          onChange={(e) => list.refine(e.target.value)}
        >
          <option value="">All · {list.facet.replaceAll("_", " ")}</option>
          {list.values.map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      )}
      <button
        type="button"
        className={control}
        disabled={list.current <= 1}
        onClick={() => list.setPage(list.current - 1)}
      >
        Previous
      </button>
      <span className="text-xs" aria-live="polite">
        {list.count} results · Page {list.current} of {list.pages}
      </span>
      <button
        type="button"
        className={control}
        disabled={list.current >= list.pages}
        onClick={() => list.setPage(list.current + 1)}
      >
        Next
      </button>
      {list.csv && (
        <button type="button" className={control} onClick={list.csv}>
          Export CSV
        </button>
      )}
      {list.error && <span role="alert">{list.error}</span>}
    </div>
  );
}
