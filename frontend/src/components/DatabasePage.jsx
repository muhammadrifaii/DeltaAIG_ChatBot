import React, { useState } from 'react';
import { CheckCircle2, Cpu, Database, Network, RefreshCw, XCircle } from 'lucide-react';
import { DEFAULT_NODE_COLOR, LABEL_COLORS } from '../utils/neovisConfig';

export function DatabasePage({ t, dbStatus, onRefresh, onBuildVector, onBackToChat, onExploreInGraph }) {
  const [loading, setLoading] = useState(false);
  const [building, setBuilding] = useState(false);
  const [buildMsg, setBuildMsg] = useState(null);

  const handleRefresh = async () => {
    setLoading(true);
    await onRefresh();
    setLoading(false);
  };

  const handleBuildVector = async () => {
    setBuilding(true);
    setBuildMsg(null);
    const res = await onBuildVector();
    setBuilding(false);
    if (res?.ok) {
      setBuildMsg(`Vector index built: ${res.document_count} nodes (${res.duration_ms} ms)`);
    } else if (res?.error) {
      setBuildMsg(res.error);
    }
  };

  const connected = !!dbStatus?.connected;
  const vec = dbStatus?.vector_local;

  return (
    <div className="flex-1 min-h-0 scroll-area bg-[#12151f] p-6 md:p-10">
      <div className="max-w-[1040px] mx-auto space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-codex text-[32px] md:text-[40px] leading-[1.1] tracking-[-0.02em] text-[#f0e7d5]">
              {t.dbTitle}
            </h1>
            <p className="mt-2.5 text-[16px] text-[#c7bfa8] max-w-[65ch]">{t.dbSub}</p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {onExploreInGraph && (
              <button
                type="button"
                onClick={() => onExploreInGraph({ type: 'overview' })}
                className="btn-codex-ghost cursor-pointer"
              >
                <Network className="w-4 h-4 text-[#2ec4b6]" />
                <span>{t.kgExploreLabel}</span>
              </button>
            )}
            <button
              type="button"
              onClick={onBackToChat}
              className="btn-codex-ghost cursor-pointer"
            >
              <span>{t.navChat}</span>
            </button>
            <button
              type="button"
              onClick={handleRefresh}
              disabled={loading}
              className="btn-gold-primary cursor-pointer disabled:opacity-60"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              <span>{t.dbRefresh}</span>
            </button>
          </div>
        </div>

        {/* Status Alert if disconnected */}
        {!connected && dbStatus?.error && (
          <div className="rounded-[12px] border border-[#f59e0b] bg-[#191d2b] p-5 flex items-start gap-3">
            <XCircle className="w-5 h-5 text-[#f59e0b] shrink-0 mt-0.5" />
            <div className="text-[14px]">
              <div className="font-semibold text-[#f0e7d5]">Neo4j Desktop Offline / Connection Error</div>
              <p className="mt-1 text-[#c7bfa8]">{dbStatus.error}</p>
            </div>
          </div>
        )}

        {/* 4 Summary Metrics */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 tabular-nums">
          <div className="codex-panel p-5">
            <div className="text-[13px] text-[#8d95ab]">{t.dbStatusLabel}</div>
            <div className="mt-2 flex items-center gap-2">
              {connected ? (
                <CheckCircle2 className="w-5 h-5 text-[#4ade80]" />
              ) : (
                <XCircle className="w-5 h-5 text-[#f59e0b]" />
              )}
              <span className="text-[20px] font-semibold text-[#f0e7d5]">
                {connected ? t.dbConnected : t.dbDisconnected}
              </span>
            </div>
          </div>

          <div className="codex-panel p-5">
            <div className="text-[13px] text-[#8d95ab]">{t.dbNameLabel}</div>
            <div className="mt-2 text-[20px] font-semibold text-[#f0e7d5]">
              {dbStatus?.database || 'neo4j'}
            </div>
            <div className="text-[12px] font-mono text-[#2ec4b6] truncate mt-1">
              {dbStatus?.uri || 'bolt://localhost:7687'}
            </div>
          </div>

          <div className="codex-panel p-5">
            <div className="text-[13px] text-[#8d95ab]">{t.dbTotalNodes}</div>
            <div className="mt-2 font-mono text-[32px] font-medium leading-[1.1] text-[#4ade80]">
              {dbStatus?.total_nodes ?? 0}
            </div>
          </div>

          <div className="codex-panel p-5">
            <div className="text-[13px] text-[#8d95ab]">{t.dbTotalRels}</div>
            <div className="mt-2 font-mono text-[32px] font-medium leading-[1.1] text-[#2ec4b6]">
              {dbStatus?.total_relationships ?? 0}
            </div>
          </div>
        </div>

        {/* Local Hybrid Vector Index Card */}
        <div className="codex-panel p-6 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#2ec4b6]" />
              <h2 className="text-[17px] font-semibold text-[#f0e7d5]">{t.dbVectorTitle}</h2>
            </div>
            <p className="text-[14px] text-[#c7bfa8] tabular-nums">
              Status:{' '}
              <strong className={vec?.ready ? 'text-[#4ade80]' : 'text-[#f59e0b]'}>
                {vec?.ready ? `${t.dbVectorReady} (${vec.document_count} docs)` : t.dbVectorNotReady}
              </strong>
              {' · '}Neo4j Vector Index: {dbStatus?.has_neo4j_vector_index ? 'Yes' : 'None (using local MiniLM index)'}
            </p>
            {buildMsg && <p className="text-[13px] font-mono text-[#2ec4b6]">{buildMsg}</p>}
          </div>

          <button
            type="button"
            onClick={handleBuildVector}
            disabled={!connected || building}
            className="btn-codex-ghost cursor-pointer disabled:opacity-50"
          >
            {building ? t.dbVectorBuilding : t.dbVectorBuild}
          </button>
        </div>

        {/* Labels and Relationship Types Lists */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 tabular-nums">
          <div className="codex-panel p-6">
            <div className="flex items-center gap-2 mb-4">
              <Database className="w-4 h-4 text-[#e09f3e]" />
              <h3 className="text-[16px] font-semibold text-[#f0e7d5]">
                {t.dbLabelsTitle} ({dbStatus?.labels?.length || 0})
              </h3>
            </div>
            <div className="space-y-1.5 max-h-[340px] scroll-area">
              {(dbStatus?.labels || []).map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => onExploreInGraph?.({ type: 'label', label: item.label })}
                  title={t.kgExploreLabel}
                  className="w-full text-left flex items-center justify-between py-2 px-2.5 rounded-[8px] hover:bg-[#202638] border-b border-[#2e364f]/60 last:border-none text-[14px] transition-colors cursor-pointer group"
                >
                  <span className="flex items-center gap-2 font-medium text-[#f0e7d5] group-hover:text-[#e09f3e] transition-colors">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: LABEL_COLORS[item.label] || DEFAULT_NODE_COLOR }}
                    />
                    {item.label}
                  </span>
                  <span className="px-2.5 py-0.5 rounded-[6px] bg-[#0d1018] border border-[#2e364f] text-[12px] font-mono text-[#4ade80]">
                    {item.count}
                  </span>
                </button>
              ))}
              {(!dbStatus?.labels || dbStatus.labels.length === 0) && (
                <p className="text-[14px] text-[#8d95ab]">—</p>
              )}
            </div>
          </div>

          <div className="codex-panel p-6">
            <div className="flex items-center gap-2 mb-4">
              <Database className="w-4 h-4 text-[#2ec4b6]" />
              <h3 className="text-[16px] font-semibold text-[#f0e7d5]">
                {t.dbRelTypesTitle} ({dbStatus?.relationship_types?.length || 0})
              </h3>
            </div>
            <div className="space-y-1.5 max-h-[340px] scroll-area">
              {(dbStatus?.relationship_types || []).map((item) => (
                <button
                  key={item.type}
                  type="button"
                  onClick={() => onExploreInGraph?.({ type: 'relationship', relType: item.type })}
                  title={t.kgExploreLabel}
                  className="w-full text-left flex items-center justify-between py-2 px-2.5 rounded-[8px] hover:bg-[#202638] border-b border-[#2e364f]/60 last:border-none text-[14px] transition-colors cursor-pointer group"
                >
                  <span className="font-mono text-[13px] text-[#f0e7d5] group-hover:text-[#2ec4b6] transition-colors">
                    {item.type}
                  </span>
                  <span className="px-2.5 py-0.5 rounded-[6px] bg-[#0d1018] border border-[#2e364f] text-[12px] font-mono text-[#2ec4b6]">
                    {item.count}
                  </span>
                </button>
              ))}
              {(!dbStatus?.relationship_types || dbStatus.relationship_types.length === 0) && (
                <p className="text-[14px] text-[#8d95ab]">—</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
