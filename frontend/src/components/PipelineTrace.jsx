import React, { useEffect, useState } from 'react';
import { CheckCircle2, ChevronDown, ChevronRight, Clock, Loader2, SkipForward, XCircle } from 'lucide-react';

const STAGE_ORDER = ['rewrite', 'scope', 'search', 'graph', 'rerank', 'prepare', 'done'];

function StatusBadge({ status, t }) {
  if (status === 'running') {
    return (
      <span className="inline-flex items-center gap-1 text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-[#2ec4b6]/15 text-[#2ec4b6]">
        <Loader2 className="w-3 h-3 animate-spin" />
        {t.statusRunning}
      </span>
    );
  }
  if (status === 'completed') {
    return (
      <span className="inline-flex items-center gap-1 text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-[#4ade80]/15 text-[#4ade80]">
        <CheckCircle2 className="w-3 h-3" />
        {t.statusCompleted}
      </span>
    );
  }
  if (status === 'skipped') {
    return (
      <span className="inline-flex items-center gap-1 text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-[#2e364f]/60 text-[#8d95ab]">
        <SkipForward className="w-3 h-3" />
        {t.statusSkipped}
      </span>
    );
  }
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1 text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-[#f43f5e]/20 text-[#f43f5e]">
        <XCircle className="w-3 h-3" />
        {t.statusFailed}
      </span>
    );
  }
  return null;
}

function StageDetails({ stageId, data }) {
  if (!data) return null;

  if (stageId === 'rewrite') {
    return (
      <div className="space-y-1.5 text-[13px] text-[#c7bfa8]">
        <div><span className="font-medium text-[#f0e7d5]">Original:</span> {data.original}</div>
        <div><span className="font-medium text-[#f0e7d5]">Rewritten:</span> {data.rewritten}</div>
        {data.note && <div className="text-[12px] text-[#8d95ab]">{data.note}</div>}
      </div>
    );
  }

  if (stageId === 'scope') {
    return (
      <div className="space-y-1 text-[13px] text-[#c7bfa8]">
        <div>
          <span className="font-medium text-[#f0e7d5]">Scope:</span>{' '}
          <span className={data.in_scope ? 'text-[#4ade80] font-medium' : 'text-[#e09f3e] font-medium'}>
            {data.in_scope ? 'In Scope (Deltarune Ch 1–5)' : 'Out of Scope'}
          </span>
        </div>
        {data.reason && <div>{data.reason}</div>}
      </div>
    );
  }

  if (stageId === 'search') {
    return (
      <div className="space-y-2 text-[13px] text-[#c7bfa8]">
        {data.keywords?.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {data.keywords.map((kw, i) => (
              <span key={i} className="px-2 py-0.5 rounded-[6px] text-[12px] bg-[#0d1018] border border-[#2e364f] text-[#f0e7d5]">
                {kw}
              </span>
            ))}
          </div>
        )}
        <div className="text-[12px] text-[#8d95ab]">
          Vector Search: {data.vector_search_active ? 'Active (all-MiniLM-L6-v2)' : (data.vector_note || 'Inactive')}
        </div>
        {data.candidates?.length > 0 && (
          <div className="space-y-1 max-h-36 scroll-area">
            {data.candidates.map((c, idx) => (
              <div key={idx} className="flex items-center justify-between text-[12px] py-1 border-b border-[#2e364f]/60 last:border-none">
                <span>
                  <span className="text-[#8d95ab]">[{c.labels?.join(':')}]</span>{' '}
                  <span className="text-[#f0e7d5]">{c.name}</span>
                </span>
                {c.cosine_score !== null && c.cosine_score !== undefined && (
                  <span className="font-mono tabular-nums text-[#2ec4b6]">cos: {Number(c.cosine_score).toFixed(3)}</span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (stageId === 'graph') {
    return (
      <div className="space-y-2 text-[13px] text-[#c7bfa8]">
        {data.error ? (
          <div className="text-[#f43f5e]">{data.error}</div>
        ) : (
          <>
            <div className="flex flex-wrap gap-4 text-[12px] text-[#f0e7d5] tabular-nums">
              <span><strong>Nodes:</strong> {data.node_count ?? 0}</span>
              <span><strong>Relationships:</strong> {data.relationship_count ?? 0}</span>
              <span><strong>Cypher Rows:</strong> {data.cypher_row_count ?? 0}</span>
            </div>
            {data.sample_nodes?.length > 0 && (
              <div className="text-[12px]">
                <span className="font-medium text-[#f0e7d5]">Entities:</span> {data.sample_nodes.join(', ')}
              </div>
            )}
            {data.cypher && (
              <pre className="p-3 rounded-[8px] bg-[#0d1018] border border-[#2e364f] text-[#c7bfa8] text-[11px] overflow-x-auto font-mono">
                {data.cypher}
              </pre>
            )}
          </>
        )}
      </div>
    );
  }

  if (stageId === 'rerank') {
    if (data.reason) return <div className="text-[13px] text-[#8d95ab]">{data.reason}</div>;
    return (
      <div className="space-y-2 text-[13px] text-[#c7bfa8]">
        <div className="flex flex-wrap gap-3 text-[12px] tabular-nums">
          <span>Threshold: <code className="text-[#2ec4b6]">{data.threshold}</code></span>
          <span className="text-[#4ade80]">Selected: {data.selected_count}</span>
          <span className="text-[#8d95ab]">Rejected: {data.rejected_count}</span>
        </div>
        {data.candidates?.length > 0 && (
          <div className="space-y-1 max-h-40 scroll-area">
            {data.candidates.map((c, idx) => (
              <div key={idx} className="flex items-center justify-between text-[12px] py-1 border-b border-[#2e364f]/60 last:border-none">
                <span className="truncate pr-2 text-[#f0e7d5]">{c.name}</span>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="font-mono tabular-nums text-[#2ec4b6]">{Number(c.relevance_score).toFixed(3)}</span>
                  <span className={`px-2 py-0.5 rounded-[6px] text-[11px] ${
                    c.status === 'selected' ? 'bg-[#4ade80]/15 text-[#4ade80]' : 'bg-[#2e364f]/60 text-[#8d95ab]'
                  }`}>
                    {c.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (stageId === 'prepare') {
    return (
      <div className="text-[13px] text-[#c7bfa8] tabular-nums">
        Context Entities: <strong className="text-[#f0e7d5]">{data.context_entities ?? 0}</strong> · Cypher Rows: <strong className="text-[#f0e7d5]">{data.cypher_rows ?? 0}</strong>
      </div>
    );
  }

  if (stageId === 'done') {
    return (
      <div className="flex flex-wrap gap-4 text-[13px] text-[#c7bfa8] tabular-nums">
        <span>Total: <strong className="text-[#f0e7d5]">{data.total_duration_ms} ms</strong></span>
        <span>References: <strong className="text-[#f0e7d5]">{data.reference_count}</strong></span>
        <span>Status: <strong className="text-[#4ade80]">{data.status}</strong></span>
      </div>
    );
  }

  return null;
}

export function PipelineTrace({ trace, isStreaming, t }) {
  const [collapsed, setCollapsed] = useState(false);
  const [openStages, setOpenStages] = useState({});
  const [nowTick, setNowTick] = useState(Date.now());

  useEffect(() => {
    if (!isStreaming) return;
    const iv = setInterval(() => setNowTick(Date.now()), 100);
    return () => clearInterval(iv);
  }, [isStreaming]);

  useEffect(() => {
    if (!isStreaming && trace?.some((s) => s.stage_id === 'done')) {
      setCollapsed(true);
    } else if (isStreaming) {
      setCollapsed(false);
    }
  }, [isStreaming, trace]);

  if (!trace || trace.length === 0) return null;

  const doneStage = trace.find((s) => s.stage_id === 'done');
  const totalMs = doneStage?.data?.total_duration_ms;

  const toggleStage = (id) => {
    setOpenStages((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const ordered = STAGE_ORDER
    .map((id) => trace.find((item) => item.stage_id === id))
    .filter(Boolean);

  return (
    <div className="mb-3 rounded-[12px] border border-[#2e364f] bg-[#191d2b] overflow-hidden">
      <button
        type="button"
        onClick={() => setCollapsed((v) => !v)}
        className="w-full px-4 py-3 flex items-center justify-between text-left hover:bg-[#202638] transition-colors cursor-pointer"
      >
        <div className="flex items-center gap-2.5 text-[13px] font-medium text-[#f0e7d5]">
          {isStreaming ? (
            <Loader2 className="w-4 h-4 text-[#2ec4b6] animate-spin" />
          ) : (
            <CheckCircle2 className="w-4 h-4 text-[#4ade80]" />
          )}
          <span>{isStreaming ? t.pipelineTitle : t.pipelineSummary}</span>
          {totalMs !== undefined && (
            <span className="text-[12px] font-normal font-mono tabular-nums text-[#8d95ab]">
              · {(totalMs / 1000).toFixed(2)}s · {ordered.length} stages
            </span>
          )}
        </div>
        <span className="text-[12px] text-[#e09f3e] font-medium flex items-center gap-1">
          {collapsed ? t.pipelineExpand : t.pipelineCollapse}
          {collapsed ? <ChevronRight className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
      </button>

      {!collapsed && (
        <div className="px-4 pb-3.5 pt-2 space-y-2 border-t border-[#2e364f] bg-[#12151f]">
          {ordered.map((stage) => {
            const isOpen = !!openStages[stage.stage_id] || stage.status === 'running';
            const liveElapsed =
              stage.status === 'running' && stage.startedAt
                ? ((nowTick - stage.startedAt) / 1000).toFixed(1) + 's'
                : stage.duration_ms !== undefined
                ? `${(stage.duration_ms / 1000).toFixed(2)}s`
                : '';

            return (
              <div key={stage.stage_id} className="rounded-[10px] border border-[#2e364f] bg-[#191d2b]">
                <button
                  type="button"
                  onClick={() => toggleStage(stage.stage_id)}
                  className="w-full px-3.5 py-2.5 flex items-center justify-between text-left text-[13px] hover:bg-[#202638] transition-colors cursor-pointer rounded-[10px]"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {isOpen ? <ChevronDown className="w-3.5 h-3.5 shrink-0 text-[#8d95ab]" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0 text-[#8d95ab]" />}
                    <span className="font-medium text-[#f0e7d5] truncate">
                      {t.stageNames[stage.stage_id] || stage.stage_id}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {liveElapsed && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-mono tabular-nums text-[#8d95ab]">
                        <Clock className="w-3 h-3" />
                        {liveElapsed}
                      </span>
                    )}
                    <StatusBadge status={stage.status} t={t} />
                  </div>
                </button>

                {isOpen && stage.data && (
                  <div className="px-4 pb-3 pt-2 border-t border-[#2e364f]/70">
                    <StageDetails stageId={stage.stage_id} data={stage.data} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
