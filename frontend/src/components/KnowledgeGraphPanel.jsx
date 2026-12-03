import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Expand,
  Maximize,
  MessageCircle,
  Minimize,
  Pause,
  Play,
  RotateCcw,
  Scan,
  Search,
  Snowflake,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';

const VIEW_W = 560;
const VIEW_H = 460;

const LABEL_COLORS = {
  Hero: '#e09f3e',
  Boss: '#f43f5e',
  Enemy: '#fb7185',
  NPC: '#4ade80',
  Item: '#2ec4b6',
  Spell: '#a78bfa',
  Puzzle: '#38bdf8',
  Lore: '#f0e7d5',
  Chapter: '#f59e0b',
  Route: '#fbbf24',
  RouteStage: '#fdba74',
  DarkWorld: '#94a3b8',
  LightWorld: '#cbd5e1',
  OST: '#c7bfa8',
};

function computeInitialPositions(nodes, edges, width = VIEW_W, height = VIEW_H) {
  if (!nodes || nodes.length === 0) return {};
  const cx = width / 2;
  const cy = height / 2;
  const pos = {};
  const n = nodes.length;
  const baseRadius = Math.min(width, height) * 0.36;

  nodes.forEach((node, idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(1, n);
    const ring = idx % 2 === 0 ? baseRadius : baseRadius * 0.62;
    pos[node.id] = {
      x: cx + Math.cos(angle) * ring,
      y: cy + Math.sin(angle) * ring,
      vx: 0,
      vy: 0,
    };
  });

  const kRepel = 2500;
  const kAttract = 0.035;
  const targetLen = 105;

  for (let iter = 0; iter < 45; iter++) {
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const a = pos[nodes[i].id];
        const b = pos[nodes[j].id];
        const dx = a.x - b.x;
        const dy = a.y - b.y;
        const dist2 = dx * dx + dy * dy + 1;
        const dist = Math.sqrt(dist2);
        const f = kRepel / dist2;
        a.vx += (dx / dist) * f;
        a.vy += (dy / dist) * f;
        b.vx -= (dx / dist) * f;
        b.vy -= (dy / dist) * f;
      }
    }

    for (const e of edges) {
      const a = pos[e.source];
      const b = pos[e.target];
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const f = (dist - targetLen) * kAttract;
      a.vx += (dx / dist) * f;
      a.vy += (dy / dist) * f;
      b.vx -= (dx / dist) * f;
      b.vy -= (dy / dist) * f;
    }

    for (const node of nodes) {
      const p = pos[node.id];
      p.vx += (cx - p.x) * 0.015;
      p.vy += (cy - p.y) * 0.015;
      p.x = Math.max(42, Math.min(width - 42, p.x + p.vx * 0.25));
      p.y = Math.max(42, Math.min(height - 42, p.y + p.vy * 0.25));
      p.vx *= 0.65;
      p.vy *= 0.65;
    }
  }
  return pos;
}

function stepPhysics(posMap, nodes, edges, draggedId, timeSec) {
  const next = {};
  for (const n of nodes) {
    const cur = posMap[n.id] || { x: VIEW_W / 2, y: VIEW_H / 2, vx: 0, vy: 0 };
    next[n.id] = { x: cur.x, y: cur.y, vx: cur.vx * 0.82, vy: cur.vy * 0.82 };
  }

  const count = nodes.length;
  const kRepel = 1400;
  for (let i = 0; i < count; i++) {
    for (let j = i + 1; j < count; j++) {
      const a = next[nodes[i].id];
      const b = next[nodes[j].id];
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const dist2 = dx * dx + dy * dy + 16;
      const dist = Math.sqrt(dist2);
      if (dist < 165) {
        const f = kRepel / dist2;
        const fx = (dx / dist) * f;
        const fy = (dy / dist) * f;
        if (nodes[i].id !== draggedId) {
          a.vx += fx;
          a.vy += fy;
        }
        if (nodes[j].id !== draggedId) {
          b.vx -= fx;
          b.vy -= fy;
        }
      }
    }
  }

  const targetLen = 105;
  for (const e of edges) {
    const a = next[e.source];
    const b = next[e.target];
    if (!a || !b) continue;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const dist = Math.sqrt(dx * dx + dy * dy) || 1;
    const f = (dist - targetLen) * 0.014;
    const fx = (dx / dist) * f;
    const fy = (dy / dist) * f;
    if (e.source !== draggedId) {
      a.vx += fx;
      a.vy += fy;
    }
    if (e.target !== draggedId) {
      b.vx -= fx;
      b.vy -= fy;
    }
  }

  const cx = VIEW_W / 2;
  const cy = VIEW_H / 2;
  nodes.forEach((n, idx) => {
    if (n.id === draggedId) return;
    const p = next[n.id];
    p.vx += (cx - p.x) * 0.004 + Math.cos(timeSec * 0.9 + idx) * 0.028;
    p.vy += (cy - p.y) * 0.004 + Math.sin(timeSec * 0.8 + idx * 1.3) * 0.028;
    p.x = Math.max(36, Math.min(VIEW_W - 36, p.x + p.vx * 0.35));
    p.y = Math.max(36, Math.min(VIEW_H - 36, p.y + p.vy * 0.35));
  });

  return next;
}

function ControlButton({ onClick, active, activeTone = 'gold', title, children, disabled = false }) {
  const toneClass = active
    ? activeTone === 'teal'
      ? 'bg-[#2ec4b6]/20 border-[#2ec4b6] text-[#2ec4b6]'
      : activeTone === 'amber'
      ? 'bg-[#f59e0b]/20 border-[#f59e0b] text-[#f59e0b]'
      : 'bg-[#e09f3e] border-[#e09f3e] text-[#12151f]'
    : 'bg-[#202638] border-[#2e364f] text-[#c7bfa8] hover:text-[#f0e7d5] hover:border-[#e09f3e]';

  return (
    <div className="relative group/ctrl">
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        title={title}
        aria-label={title}
        className={`w-8 h-8 inline-flex items-center justify-center rounded-[8px] border transition-colors cursor-pointer disabled:opacity-40 ${toneClass}`}
      >
        {children}
      </button>
      <div
        role="tooltip"
        className="pointer-events-none absolute bottom-full mb-2 left-1/2 -translate-x-1/2 z-50 px-2.5 py-1 rounded-[8px] bg-[#0d1018] border border-[#2e364f] text-[11px] font-medium text-[#f0e7d5] whitespace-nowrap opacity-0 group-hover/ctrl:opacity-100 transition-opacity"
      >
        {title}
      </div>
    </div>
  );
}

export function KnowledgeGraphPanel({
  t,
  graphData,
  selectedNode,
  setSelectedNode,
  onAskAboutNode,
  onExpandNode,
  onLoadOverview,
  onSearchGraph,
  onClose,
}) {
  const [positions, setPositions] = useState({});
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [filterText, setFilterText] = useState('');
  const [draggingNodeId, setDraggingNodeId] = useState(null);
  const [panning, setPanning] = useState(false);
  const [isFrozen, setIsFrozen] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const panelRef = useRef(null);
  const svgRef = useRef(null);
  const lastPointerRef = useRef({ x: 0, y: 0 });
  const posRef = useRef({});
  const draggingRef = useRef(null);

  const nodes = graphData?.nodes || [];
  const edges = graphData?.edges || [];

  useEffect(() => {
    const init = computeInitialPositions(nodes, edges);
    posRef.current = init;
    setPositions(init);
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, [nodes, edges]);

  useEffect(() => {
    draggingRef.current = draggingNodeId;
  }, [draggingNodeId]);

  useEffect(() => {
    if (nodes.length === 0 || isPaused || isFrozen) return;
    let rafId;
    let lastTick = 0;

    const animate = (ts) => {
      if (ts - lastTick >= 32) {
        lastTick = ts;
        const nextPos = stepPhysics(posRef.current, nodes, edges, draggingRef.current, ts / 1000);
        posRef.current = nextPos;
        setPositions(nextPos);
      }
      rafId = requestAnimationFrame(animate);
    };
    rafId = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(rafId);
  }, [nodes, edges, isPaused, isFrozen]);

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement === panelRef.current));
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const onWheel = (e) => {
      e.preventDefault();
      const step = e.deltaY < 0 ? 0.14 : -0.14;
      setZoom((z) => Math.min(3.0, Math.max(0.35, +(z + step).toFixed(2))));
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [nodes.length]);

  const filteredIds = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q) return null;
    return new Set(
      nodes
        .filter((n) => n.display_name.toLowerCase().includes(q) || n.labels?.some((l) => l.toLowerCase().includes(q)))
        .map((n) => n.id)
    );
  }, [nodes, filterText]);

  const relatedEdges = useMemo(() => {
    if (!selectedNode) return [];
    const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));
    return edges
      .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
      .map((e) => {
        const isOut = e.source === selectedNode.id;
        const other = nodeMap[isOut ? e.target : e.source];
        return {
          id: e.id,
          type: e.type,
          direction: isOut ? '→' : '←',
          otherName: other?.display_name || (isOut ? e.target : e.source),
          otherLabel: other?.primary_label || '',
          otherNode: other,
        };
      });
  }, [selectedNode, nodes, edges]);

  const getSvgRenderScale = () => {
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0 || rect.height === 0) return 1;
    return Math.min(rect.width / VIEW_W, rect.height / VIEW_H);
  };

  const handlePointerDownCanvas = (e) => {
    if (e.target === svgRef.current) {
      setPanning(true);
      lastPointerRef.current = { x: e.clientX, y: e.clientY };
      e.currentTarget.setPointerCapture?.(e.pointerId);
    }
  };

  const handlePointerMoveCanvas = (e) => {
    if (!draggingNodeId && !panning) return;
    const svgScale = getSvgRenderScale();
    const rawDx = (e.clientX - lastPointerRef.current.x) / svgScale;
    const rawDy = (e.clientY - lastPointerRef.current.y) / svgScale;
    lastPointerRef.current = { x: e.clientX, y: e.clientY };

    if (draggingNodeId) {
      const dx = rawDx / zoom;
      const dy = rawDy / zoom;
      const prev = posRef.current;
      const cur = prev[draggingNodeId] || { x: VIEW_W / 2, y: VIEW_H / 2, vx: 0, vy: 0 };
      const updated = {
        ...prev,
        [draggingNodeId]: { ...cur, x: cur.x + dx, y: cur.y + dy, vx: 0, vy: 0 },
      };
      posRef.current = updated;
      setPositions(updated);
    } else if (panning) {
      setPan((p) => ({ x: p.x + rawDx, y: p.y + rawDy }));
    }
  };

  const handlePointerUpCanvas = () => {
    setDraggingNodeId(null);
    setPanning(false);
  };

  const resetView = useCallback(() => {
    const fresh = computeInitialPositions(nodes, edges);
    posRef.current = fresh;
    setPositions(fresh);
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, [nodes, edges]);

  const fitToScreen = useCallback(() => {
    if (!nodes.length) return;
    const pts = nodes.map((n) => posRef.current[n.id]).filter(Boolean);
    if (!pts.length) return;

    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const p of pts) {
      if (p.x < minX) minX = p.x;
      if (p.x > maxX) maxX = p.x;
      if (p.y < minY) minY = p.y;
      if (p.y > maxY) maxY = p.y;
    }

    const pad = 54;
    const boxW = Math.max(80, maxX - minX + pad * 2);
    const boxH = Math.max(80, maxY - minY + pad * 2);
    const nextZoom = Math.min(2.2, Math.max(0.4, +Math.min(VIEW_W / boxW, VIEW_H / boxH).toFixed(2)));
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;

    setZoom(nextZoom);
    setPan({
      x: VIEW_W / 2 - cx * nextZoom,
      y: VIEW_H / 2 - cy * nextZoom,
    });
  }, [nodes]);

  const toggleFullscreen = async () => {
    try {
      if (!isFullscreen) {
        if (panelRef.current?.requestFullscreen) {
          await panelRef.current.requestFullscreen();
          setIsFullscreen(true);
        } else {
          setIsFullscreen(true);
        }
      } else {
        if (document.fullscreenElement) {
          await document.exitFullscreen();
        }
        setIsFullscreen(false);
      }
    } catch {
      setIsFullscreen((v) => !v);
    }
  };

  const statusBadge = isPaused
    ? { label: t.kgStatusPaused, color: 'text-[#f59e0b] border-[#f59e0b]/50' }
    : isFrozen
    ? { label: t.kgStatusFrozen, color: 'text-[#2ec4b6] border-[#2ec4b6]/50' }
    : { label: t.kgStatusActive, color: 'text-[#4ade80] border-[#4ade80]/50' };

  return (
    <aside
      ref={panelRef}
      className={
        isFullscreen
          ? 'fixed inset-0 z-50 w-full h-full bg-[#191d2b] flex flex-col min-h-0'
          : 'fixed inset-0 z-40 lg:static lg:inset-auto w-full lg:w-[410px] xl:w-[450px] shrink-0 border-l border-[#2e364f] bg-[#191d2b] flex flex-col min-h-0 h-full'
      }
    >
      {/* Header */}
      <div className="px-4 py-3.5 min-h-[64px] border-b border-[#2e364f] flex items-center justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-[1.2] text-[#f0e7d5] truncate">
            {t.kgTitle}
          </h2>
          <div className="text-[12px] text-[#8d95ab] flex items-center gap-2 tabular-nums">
            <span>{nodes.length} {t.kgNodesLabel} · {edges.length} {t.kgEdgesLabel}</span>
            <span className="font-mono text-[#2ec4b6]">{Math.round(zoom * 100)}%</span>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={toggleFullscreen}
            title={isFullscreen ? t.kgExitFullscreen : t.kgFullscreen}
            aria-label={isFullscreen ? t.kgExitFullscreen : t.kgFullscreen}
            className="w-9 h-9 inline-flex items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#f0e7d5] hover:border-[#e09f3e] transition-colors cursor-pointer"
          >
            {isFullscreen ? <Minimize className="w-4 h-4" /> : <Maximize className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={() => {
              if (isFullscreen && document.fullscreenElement) {
                document.exitFullscreen().catch(() => {});
              }
              setIsFullscreen(false);
              onClose();
            }}
            className="w-9 h-9 inline-flex items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#f43f5e] hover:border-[#f43f5e] transition-colors cursor-pointer"
            title={t.kgToggleClose}
            aria-label={t.kgToggleClose}
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Live Neo4j Graph Search */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (filterText.trim()) onSearchGraph(filterText.trim());
        }}
        className="px-4 py-2.5 border-b border-[#2e364f] flex items-center gap-2"
      >
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-[#8d95ab] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={filterText}
            onChange={(e) => setFilterText(e.target.value)}
            placeholder={t.kgSearchPlaceholder}
            className="w-full pl-8.5 pr-3 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#0d1018] text-[13px] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none focus:border-[#2ec4b6]"
          />
        </div>
        <button
          type="button"
          onClick={onLoadOverview}
          className="px-3 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#202638] text-[12px] font-medium text-[#f0e7d5] hover:border-[#e09f3e] cursor-pointer transition-colors"
        >
          Overview
        </button>
      </form>

      {/* Interactive SVG Graph Canvas (Actual spatial graph surface) */}
      <div className="relative flex-1 min-h-[260px] bg-[#0d1018] overflow-hidden select-none touch-none">
        {nodes.length > 0 && (
          <div className="pointer-events-none absolute top-3 left-3 z-20 flex items-center gap-2">
            <span className={`px-2.5 py-1 rounded-[6px] bg-[#191d2b]/95 border text-[11px] font-medium ${statusBadge.color}`}>
              {statusBadge.label}
            </span>
            <span className="hidden sm:inline-block px-2.5 py-1 rounded-[6px] bg-[#191d2b]/90 border border-[#2e364f] text-[11px] text-[#8d95ab]">
              {t.kgHint}
            </span>
          </div>
        )}

        {nodes.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center p-6 text-center gap-3">
            <p className="text-[13px] text-[#c7bfa8] max-w-[260px]">{t.kgEmpty}</p>
            <button type="button" onClick={onLoadOverview} className="btn-codex-ghost py-2 px-4 text-[13px] cursor-pointer">
              {t.kgLoadOverview}
            </button>
          </div>
        ) : (
          <svg
            ref={svgRef}
            className="w-full h-full cursor-grab active:cursor-grabbing"
            viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
            onPointerDown={handlePointerDownCanvas}
            onPointerMove={handlePointerMoveCanvas}
            onPointerUp={handlePointerUpCanvas}
            onPointerCancel={handlePointerUpCanvas}
          >
            <defs>
              <marker id="arrow" viewBox="0 0 10 10" refX="18" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#8d95ab" />
              </marker>
            </defs>

            <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
              {edges.map((e) => {
                const s = positions[e.source];
                const d = positions[e.target];
                if (!s || !d) return null;
                const dimmed = filteredIds && !(filteredIds.has(e.source) || filteredIds.has(e.target));
                const mx = (s.x + d.x) / 2;
                const my = (s.y + d.y) / 2;
                return (
                  <g key={e.id} opacity={dimmed ? 0.15 : 0.78}>
                    <line
                      x1={s.x}
                      y1={s.y}
                      x2={d.x}
                      y2={d.y}
                      stroke="#2e364f"
                      strokeWidth="1.4"
                      markerEnd="url(#arrow)"
                    />
                    <text
                      x={mx}
                      y={my - 3}
                      textAnchor="middle"
                      fontSize="7.5"
                      fill="#8d95ab"
                      className="pointer-events-none"
                    >
                      {e.type}
                    </text>
                  </g>
                );
              })}

              {nodes.map((n) => {
                const p = positions[n.id];
                if (!p) return null;
                const isSelected = selectedNode?.id === n.id;
                const isDragged = draggingNodeId === n.id;
                const dimmed = filteredIds && !filteredIds.has(n.id);
                const color = LABEL_COLORS[n.primary_label] || '#e09f3e';
                return (
                  <g
                    key={n.id}
                    transform={`translate(${p.x}, ${p.y})`}
                    opacity={dimmed ? 0.2 : 1}
                    className="cursor-grab active:cursor-grabbing"
                    onPointerDown={(ev) => {
                      ev.stopPropagation();
                      ev.currentTarget.setPointerCapture?.(ev.pointerId);
                      setDraggingNodeId(n.id);
                      lastPointerRef.current = { x: ev.clientX, y: ev.clientY };
                      setSelectedNode(n);
                    }}
                  >
                    {(isSelected || isDragged) && (
                      <circle r="19" fill="none" stroke="#2ec4b6" strokeWidth="2.2" strokeDasharray="3 2" />
                    )}
                    <circle r="13" fill={color} stroke="#0d1018" strokeWidth="2.5" />
                    <text
                      y="24"
                      textAnchor="middle"
                      fontSize="9.5"
                      fontWeight="500"
                      fill="#f0e7d5"
                      className="pointer-events-none"
                    >
                      {n.display_name.length > 20 ? n.display_name.slice(0, 19) + '…' : n.display_name}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>
        )}

        {/* Interactive Graph Visualization Controls Dock */}
        {nodes.length > 0 && (
          <div className="absolute bottom-3 left-1/2 -translate-x-1/2 z-20 flex items-center gap-1.5 px-2.5 py-1.5 rounded-[12px] bg-[#191d2b]/95 border border-[#2e364f] backdrop-blur-sm">
            <ControlButton
              onClick={() => setZoom((z) => Math.max(0.35, +(z - 0.2).toFixed(2)))}
              title={t.kgZoomOut}
            >
              <ZoomOut className="w-4 h-4" />
            </ControlButton>

            <ControlButton
              onClick={() => setZoom((z) => Math.min(3.0, +(z + 0.2).toFixed(2)))}
              title={t.kgZoomIn}
            >
              <ZoomIn className="w-4 h-4" />
            </ControlButton>

            <div className="w-px h-5 bg-[#2e364f] mx-0.5" />

            <ControlButton
              onClick={() => setIsFrozen((f) => !f)}
              active={isFrozen}
              activeTone="teal"
              title={isFrozen ? t.kgUnfreeze : t.kgFreeze}
            >
              <Snowflake className="w-4 h-4" />
            </ControlButton>

            <ControlButton
              onClick={() => setIsPaused((p) => !p)}
              active={isPaused}
              activeTone="amber"
              title={isPaused ? t.kgResume : t.kgPause}
            >
              {isPaused ? <Play className="w-4 h-4" /> : <Pause className="w-4 h-4" />}
            </ControlButton>

            <div className="w-px h-5 bg-[#2e364f] mx-0.5" />

            <ControlButton onClick={fitToScreen} title={t.kgFitScreen}>
              <Scan className="w-4 h-4" />
            </ControlButton>

            <ControlButton onClick={resetView} title={t.kgReset}>
              <RotateCcw className="w-4 h-4" />
            </ControlButton>

            <ControlButton
              onClick={toggleFullscreen}
              active={isFullscreen}
              title={isFullscreen ? t.kgExitFullscreen : t.kgFullscreen}
            >
              {isFullscreen ? <Minimize className="w-4 h-4" /> : <Maximize className="w-4 h-4" />}
            </ControlButton>
          </div>
        )}
      </div>

      {/* Selected Node Detail Drawer */}
      {selectedNode && (
        <div className="border-t border-[#2e364f] bg-[#202638] p-4 max-h-[290px] scroll-area space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="flex flex-wrap gap-1.5 mb-1.5">
                {selectedNode.labels?.map((lbl) => (
                  <span
                    key={lbl}
                    className="px-2 py-0.5 rounded-[6px] text-[11px] font-semibold text-[#12151f]"
                    style={{ backgroundColor: LABEL_COLORS[lbl] || '#e09f3e' }}
                  >
                    {lbl}
                  </span>
                ))}
              </div>
              <h3 className="font-codex text-[20px] leading-[1.2] text-[#f0e7d5]">
                {selectedNode.display_name}
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setSelectedNode(null)}
              className="p-1.5 rounded-[8px] hover:bg-[#191d2b] text-[#c7bfa8] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onAskAboutNode(selectedNode)}
              className="btn-gold-primary py-2 px-3.5 text-[12px] cursor-pointer"
            >
              <MessageCircle className="w-3.5 h-3.5" />
              <span>{t.kgAskAboutNode}</span>
            </button>
            <button
              type="button"
              onClick={() => onExpandNode(selectedNode.id)}
              className="btn-codex-ghost py-2 px-3.5 text-[12px] cursor-pointer"
            >
              <Expand className="w-3.5 h-3.5 text-[#2ec4b6]" />
              <span>{t.kgExpandNeighbors}</span>
            </button>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1">
              {t.kgProperties}
            </div>
            <div className="space-y-1 text-[12px]">
              {Object.entries(selectedNode.properties || {}).map(([k, v]) => (
                <div key={k} className="grid grid-cols-[110px_1fr] gap-2 py-1 border-b border-[#2e364f]/70 last:border-none">
                  <span className="font-medium text-[#c7bfa8] truncate">{k}</span>
                  <span className="text-[#f0e7d5] break-words">
                    {Array.isArray(v) ? v.join(', ') : String(v)}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {relatedEdges.length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1">
                {t.kgRelationships} ({relatedEdges.length})
              </div>
              <div className="space-y-1 text-[12px]">
                {relatedEdges.map((re) => (
                  <button
                    key={re.id}
                    type="button"
                    onClick={() => re.otherNode && setSelectedNode(re.otherNode)}
                    className="w-full text-left flex items-center justify-between px-3 py-1.5 rounded-[8px] hover:bg-[#191d2b] cursor-pointer"
                  >
                    <span className="text-[#c7bfa8]">
                      <span className="font-mono text-[#2ec4b6]">{re.direction} {re.type}</span>{' '}
                      <span className="text-[#f0e7d5]">{re.otherName}</span>
                    </span>
                    <span className="text-[11px] text-[#8d95ab]">{re.otherLabel}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
