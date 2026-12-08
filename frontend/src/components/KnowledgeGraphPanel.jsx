import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Code2,
  Expand,
  Filter,
  Loader2,
  Maximize,
  MessageCircle,
  Minimize,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Scan,
  Search,
  Snowflake,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import {
  CYPHER_PRESETS,
  DEFAULT_NODE_COLOR,
  DEFAULT_OVERVIEW_CYPHER,
  LABEL_COLORS,
  NeoVisClass,
  NeoVisEvents,
  RELATIONSHIP_COLORS,
  convertSnapshotToNeovisPayload,
  createNeovisConfig,
  isDirectBoltMode,
  normalizeSelectedNeovisEdge,
  normalizeSelectedNeovisNode,
} from '../utils/neovisConfig';

async function apiJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
  return data;
}

function escapeCypherIdent(ident) {
  return '`' + String(ident || '').replace(/`/g, '``') + '`';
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
  lang = 'id',
  dbStatus,
  graphRequest,
  onAskAboutNode,
  onClose,
}) {
  const reactId = useId();
  const containerId = useMemo(
    () => `neovis-graph-${reactId.replace(/[^a-zA-Z0-9_-]/g, '')}`,
    [reactId]
  );

  const [nodeCount, setNodeCount] = useState(0);
  const [edgeCount, setEdgeCount] = useState(0);
  const [graphLabels, setGraphLabels] = useState([]);
  const [zoom, setZoom] = useState(1);

  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [relatedEdges, setRelatedEdges] = useState([]);

  const [searchText, setSearchText] = useState('');
  const [activeLabel, setActiveLabel] = useState('ALL');
  const [activeRelType, setActiveRelType] = useState(null);
  const [cypherOpen, setCypherOpen] = useState(false);
  const [cypherInput, setCypherInput] = useState(DEFAULT_OVERVIEW_CYPHER);
  const [activeCypher, setActiveCypher] = useState(DEFAULT_OVERVIEW_CYPHER);

  const [isLoading, setIsLoading] = useState(false);
  const [isExpanding, setIsExpanding] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [isFrozen, setIsFrozen] = useState(false);
  const [isStabilized, setIsStabilized] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const panelRef = useRef(null);
  const canvasHostRef = useRef(null);
  const vizRef = useRef(null);
  const attachedNetworkRef = useRef(null);
  const elementIdMapRef = useRef({ nodes: {}, edges: {}, by_element_id: {} });
  const pendingFocusElementIdRef = useRef(null);
  const lastRequestRef = useRef({ type: 'overview' });
  const lastClickGuardRef = useRef({ kind: '', id: null, at: 0 });
  const isMountedRef = useRef(true);
  const directBolt = isDirectBoltMode();

  const availableLabels = useMemo(() => {
    const labelMap = new Map();
    for (const item of dbStatus?.labels || []) {
      if (item?.label) labelMap.set(item.label, item.count);
    }
    for (const lbl of graphLabels) {
      if (lbl && !labelMap.has(lbl)) labelMap.set(lbl, null);
    }
    if (labelMap.size === 0) {
      for (const lbl of Object.keys(LABEL_COLORS)) {
        labelMap.set(lbl, null);
      }
    }
    return [...labelMap.entries()].map(([label, count]) => ({ label, count }));
  }, [dbStatus?.labels, graphLabels]);

  const computeRelatedEdgesForNode = useCallback((neovisNodeId) => {
    const viz = vizRef.current;
    if (!viz || neovisNodeId === null || neovisNodeId === undefined) return [];
    const allEdges = viz.edges?.get?.() || [];
    const allNodes = viz.nodes;
    return allEdges
      .filter((e) => String(e.from) === String(neovisNodeId) || String(e.to) === String(neovisNodeId))
      .map((e) => {
        const isOut = String(e.from) === String(neovisNodeId);
        const otherId = isOut ? e.to : e.from;
        const otherVisNode = allNodes?.get?.(otherId);
        const otherNorm = otherVisNode
          ? normalizeSelectedNeovisNode(otherVisNode, elementIdMapRef.current)
          : null;
        return {
          id: e.id,
          type: e.raw?.type || e.label || 'RELATED',
          direction: isOut ? '→' : '←',
          otherNeovisId: otherId,
          otherName: otherNorm?.display_name || String(otherId),
          otherLabel: otherNorm?.primary_label || '',
          otherNode: otherNorm,
        };
      });
  }, []);

  const focusNeovisNodeById = useCallback(
    (neovisId) => {
      const viz = vizRef.current;
      if (!viz || neovisId === null || neovisId === undefined) return;
      const visNode = viz.nodes?.get?.(neovisId);
      if (!visNode) return;
      const normalized = normalizeSelectedNeovisNode(visNode, elementIdMapRef.current);
      setSelectedEdge(null);
      setSelectedNode(normalized);
      setRelatedEdges(computeRelatedEdgesForNode(neovisId));
      try {
        viz.network?.selectNodes?.([neovisId]);
        viz.network?.focus?.(neovisId, {
          scale: Math.max(1.05, Math.min(1.6, viz.network?.getScale?.() || 1.15)),
          animation: { duration: 320, easingFunction: 'easeInOutQuad' },
        });
      } catch {
        // Ignore animation error if canvas is transitioning
      }
    },
    [computeRelatedEdgesForNode]
  );

  const syncStatsFromViz = useCallback(() => {
    const viz = vizRef.current;
    if (!viz) return;
    const allNodes = viz.nodes?.get?.() || [];
    const allEdges = viz.edges?.get?.() || [];
    setNodeCount(allNodes.length);
    setEdgeCount(allEdges.length);

    const lblSet = new Set();
    for (const n of allNodes) {
      for (const l of n.raw?.labels || []) lblSet.add(l);
    }
    setGraphLabels([...lblSet].sort());

    if (viz.network) {
      try {
        setZoom(Number((viz.network.getScale() || 1).toFixed(2)));
      } catch {
        // Ignore
      }
    }
  }, []);

  const attachNetworkListeners = useCallback(() => {
    const viz = vizRef.current;
    const network = viz?.network;
    if (!network || attachedNetworkRef.current === network) return;
    attachedNetworkRef.current = network;

    network.on('zoom', () => {
      if (!isMountedRef.current) return;
      try {
        setZoom(Number((network.getScale() || 1).toFixed(2)));
      } catch {
        // Ignore
      }
    });

    network.on('stabilizationIterationsDone', () => {
      if (!isMountedRef.current) return;
      setIsStabilized(true);
    });

    network.on('click', (params) => {
      if (!isMountedRef.current) return;
      if (params.nodes.length === 0 && params.edges.length === 0) {
        setSelectedNode(null);
        setSelectedEdge(null);
        setRelatedEdges([]);
      }
    });
  }, []);

  const mergeElementIdMap = useCallback((incoming, replace = true) => {
    if (!incoming) return;
    if (replace) {
      elementIdMapRef.current = {
        nodes: { ...(incoming.nodes || {}) },
        edges: { ...(incoming.edges || {}) },
        by_element_id: { ...(incoming.by_element_id || {}) },
      };
    } else {
      elementIdMapRef.current = {
        nodes: { ...elementIdMapRef.current.nodes, ...(incoming.nodes || {}) },
        edges: { ...elementIdMapRef.current.edges, ...(incoming.edges || {}) },
        by_element_id: { ...elementIdMapRef.current.by_element_id, ...(incoming.by_element_id || {}) },
      };
    }
  }, []);

  const executeRequest = useCallback(
    (req, { append = false } = {}) => {
      const viz = vizRef.current;
      if (!viz) return;

      if (!append) {
        lastRequestRef.current = req;
        setIsLoading(true);
        setSelectedNode(null);
        setSelectedEdge(null);
        setRelatedEdges([]);
      } else {
        setIsExpanding(true);
      }
      setErrorMsg(null);
      setIsStabilized(false);

      if (req.focusNodeId) {
        pendingFocusElementIdRef.current = req.focusNodeId;
      }

      if (directBolt && req.type !== 'snapshot-only') {
        let cypher = DEFAULT_OVERVIEW_CYPHER;
        let params = {};
        if (req.type === 'cypher') {
          cypher = req.cypher || DEFAULT_OVERVIEW_CYPHER;
          params = req.params || {};
        } else if (req.type === 'label') {
          cypher = `MATCH (n:${escapeCypherIdent(req.label)}) OPTIONAL MATCH (n)-[r]-(m) RETURN n, r, m LIMIT 80`;
        } else if (req.type === 'relationship') {
          cypher = `MATCH (n)-[r:${escapeCypherIdent(req.relType)}]->(m) RETURN n, r, m LIMIT 80`;
        } else if (req.type === 'search') {
          const terms = String(req.q || '')
            .split(/\s+/)
            .map((s) => s.trim().toLowerCase())
            .filter((s) => s.length >= 2);
          params = { terms: terms.length ? terms : [String(req.q || '').trim().toLowerCase()] };
          cypher =
            "MATCH (n) WHERE any(term IN $terms WHERE toLower(coalesce(n.name, '')) CONTAINS term OR toLower(coalesce(n.title, '')) CONTAINS term OR toLower(coalesce(n.stage_name, '')) CONTAINS term OR toLower(coalesce(n.summary, '')) CONTAINS term) WITH n LIMIT 24 OPTIONAL MATCH (n)-[r]-(m) RETURN n, r, m LIMIT 100";
        } else if (req.type === 'expand') {
          cypher = 'MATCH (n) WHERE elementId(n) = $node_id OPTIONAL MATCH (n)-[r]-(m) RETURN n, r, m LIMIT 45';
          params = { node_id: req.nodeId };
        } else if (req.type === 'chat-graph' && req.nodeIds?.length) {
          cypher =
            req.intent === 'character_biography'
              ? "MATCH (n) WHERE elementId(n) IN $node_ids OPTIONAL MATCH (n)-[r]->(m) WHERE elementId(m) IN $node_ids AND (type(r) IN ['FRIEND_OF', 'FAMILY_OF', 'MANIFESTS_AS', 'ENTERED_DARK_WORLD', 'APPEARS_IN', 'LOCATED_IN', 'HAS_THEME'] OR (type(r) = 'INVOLVES' AND (n:Lore OR m:Lore))) AND NOT type(r) IN ['DROPS', 'REQUIRES_ITEM', 'DEFEATS_SECRET_BOSS', 'CAN_EQUIP', 'CAN_CAST', 'CRAFTS', 'CRAFTED_FROM', 'SELLS', 'RECRUITS', 'REWARDS', 'GIVES'] RETURN n, r, m LIMIT 35"
              : 'MATCH (n) WHERE elementId(n) IN $node_ids OPTIONAL MATCH (n)-[r]->(m) WHERE elementId(m) IN $node_ids RETURN n, r, m LIMIT 35';
          params = { node_ids: req.nodeIds };
        }

        if (!append) {
          setActiveCypher(cypher);
          setCypherInput(cypher);
          viz.renderWithCypher(cypher, params);
        } else {
          viz.updateWithCypher(cypher, params);
        }
        return;
      }

      const dataFn = async () => {
        let payload;
        if (req.type === 'overview') {
          payload = await apiJson('/api/graph/neovis/overview?limit=65');
        } else if (req.type === 'label') {
          payload = await apiJson(`/api/graph/neovis/label/${encodeURIComponent(req.label)}?limit=80`);
        } else if (req.type === 'relationship') {
          payload = await apiJson(
            `/api/graph/neovis/relationship/${encodeURIComponent(req.relType)}?limit=80`
          );
        } else if (req.type === 'search') {
          payload = await apiJson(`/api/graph/neovis/search?q=${encodeURIComponent(req.q)}&limit=100`);
        } else if (req.type === 'cypher') {
          payload = await apiJson('/api/graph/neovis/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              cypher: req.cypher,
              params: req.params || {},
              limit: req.limit || 120,
            }),
          });
        } else if (req.type === 'expand') {
          payload = await apiJson(
            `/api/graph/neovis/node/${encodeURIComponent(req.nodeId)}?limit=45`
          );
        } else if (req.type === 'chat-graph') {
          const ids =
            req.nodeIds?.length > 0
              ? req.nodeIds
              : (req.graphSnapshot?.nodes || []).map((n) => n.id).filter(Boolean);
          if (ids.length > 0) {
            try {
              payload = await apiJson('/api/graph/neovis/nodes', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  node_ids: ids,
                  limit: 35,
                  intent: req.intent || req.graphSnapshot?.intent || null,
                }),
              });
            } catch (liveErr) {
              if (req.graphSnapshot?.nodes?.length > 0) {
                payload = convertSnapshotToNeovisPayload(req.graphSnapshot);
              } else {
                throw liveErr;
              }
            }
          } else if (req.graphSnapshot?.nodes?.length > 0) {
            payload = convertSnapshotToNeovisPayload(req.graphSnapshot);
          } else {
            payload = await apiJson('/api/graph/neovis/overview?limit=65');
          }
        } else {
          payload = await apiJson('/api/graph/neovis/overview?limit=65');
        }

        mergeElementIdMap(payload?.element_id_map, !append);
        if (!append && payload?.cypher) {
          setActiveCypher(payload.cypher);
          setCypherInput(payload.cypher);
        }
        return payload?.records || [];
      };

      if (append) {
        viz.updateWithFunction(dataFn);
      } else {
        viz.renderWithFunction(dataFn);
      }
    },
    [directBolt, mergeElementIdMap]
  );

  // Initialize Neovis.js instance once on mount
  useEffect(() => {
    isMountedRef.current = true;
    const containerEl = document.getElementById(containerId);
    if (!containerEl) return;

    const config = createNeovisConfig({
      containerId,
      initialCypher: DEFAULT_OVERVIEW_CYPHER,
    });

    const viz = new NeoVisClass(config);
    vizRef.current = viz;
    attachedNetworkRef.current = null;

    viz.registerOnEvent(NeoVisEvents.CompletionEvent, () => {
      if (!isMountedRef.current) return;
      setIsLoading(false);
      setIsExpanding(false);
      attachNetworkListeners();
      syncStatsFromViz();

      if (viz.network) {
        try {
          viz.network.setOptions({ physics: { enabled: !isFrozen } });
        } catch {
          // Ignore
        }
      }

      // If a specific node was requested for focus (e.g. from Chat Source Reference)
      const pendingElemId = pendingFocusElementIdRef.current;
      if (pendingElemId) {
        pendingFocusElementIdRef.current = null;
        const mappedIdStr = elementIdMapRef.current?.by_element_id?.[pendingElemId];
        let targetNeovisId = mappedIdStr !== undefined ? Number(mappedIdStr) : null;
        if (targetNeovisId === null || Number.isNaN(targetNeovisId) || !viz.nodes?.get?.(targetNeovisId)) {
          const match = (viz.nodes?.get?.() || []).find(
            (n) =>
              String(n.raw?.elementId) === String(pendingElemId) ||
              String(elementIdMapRef.current?.nodes?.[String(n.id)]) === String(pendingElemId) ||
              String(n.id) === String(pendingElemId)
          );
          targetNeovisId = match ? match.id : null;
        }
        if (targetNeovisId !== null) {
          setTimeout(() => focusNeovisNodeById(targetNeovisId), 120);
        }
      }

      // Refresh related edges if a node is currently selected (e.g. after 1-hop expand)
      setSelectedNode((prev) => {
        if (prev && prev.neovisId !== undefined) {
          setRelatedEdges(computeRelatedEdgesForNode(prev.neovisId));
        }
        return prev;
      });
    });

    viz.registerOnEvent(NeoVisEvents.ClickNodeEvent, ({ nodeId, node }) => {
      if (!isMountedRef.current || !node) return;
      const now = Date.now();
      const guard = lastClickGuardRef.current;
      if (guard.kind === 'node' && String(guard.id) === String(nodeId) && now - guard.at < 45) {
        return;
      }
      lastClickGuardRef.current = { kind: 'node', id: nodeId, at: now };

      const normalized = normalizeSelectedNeovisNode(node, elementIdMapRef.current);
      setSelectedEdge(null);
      setSelectedNode(normalized);
      setRelatedEdges(computeRelatedEdgesForNode(nodeId));
    });

    viz.registerOnEvent(NeoVisEvents.ClickEdgeEvent, ({ edgeId, edge }) => {
      if (!isMountedRef.current || !edge) return;
      const now = Date.now();
      const guard = lastClickGuardRef.current;
      if (guard.kind === 'edge' && String(guard.id) === String(edgeId) && now - guard.at < 45) {
        return;
      }
      lastClickGuardRef.current = { kind: 'edge', id: edgeId, at: now };

      const normalized = normalizeSelectedNeovisEdge(edge, viz.nodes, elementIdMapRef.current);
      setSelectedNode(null);
      setRelatedEdges([]);
      setSelectedEdge(normalized);
    });

    viz.registerOnEvent(NeoVisEvents.ErrorEvent, ({ error }) => {
      if (!isMountedRef.current) return;
      setIsLoading(false);
      setIsExpanding(false);
      setErrorMsg(error?.message || String(error || 'Neo4j query failed'));
    });

    // Trigger initial render based on graphRequest or default overview
    if (graphRequest) {
      if (graphRequest.type === 'label') {
        setActiveLabel(graphRequest.label);
        setActiveRelType(null);
      } else if (graphRequest.type === 'relationship') {
        setActiveLabel('ALL');
        setActiveRelType(graphRequest.relType);
      } else {
        setActiveLabel('ALL');
        setActiveRelType(null);
      }
      executeRequest(graphRequest);
    } else {
      executeRequest({ type: 'overview' });
    }

    return () => {
      isMountedRef.current = false;
      try {
        viz.network?.destroy?.();
      } catch {
        // Ignore cleanup errors
      }
      vizRef.current = null;
      attachedNetworkRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [containerId]);

  // React to subsequent graphRequest updates from App (Chat RAG, Reference focus, Database label click)
  const lastHandledTsRef = useRef(graphRequest?.ts || 0);
  useEffect(() => {
    if (!graphRequest || !vizRef.current) return;
    if (graphRequest.ts && graphRequest.ts === lastHandledTsRef.current) return;
    lastHandledTsRef.current = graphRequest.ts || Date.now();

    if (graphRequest.type === 'label') {
      setActiveLabel(graphRequest.label);
      setActiveRelType(null);
      setSearchText('');
    } else if (graphRequest.type === 'relationship') {
      setActiveLabel('ALL');
      setActiveRelType(graphRequest.relType);
      setSearchText('');
    } else if (graphRequest.type === 'overview') {
      setActiveLabel('ALL');
      setActiveRelType(null);
      setSearchText('');
    } else {
      setActiveLabel('ALL');
      setActiveRelType(null);
    }

    executeRequest(graphRequest);
  }, [graphRequest, executeRequest]);

  // Keep vis-network canvas crisp on container resize / fullscreen transitions
  useEffect(() => {
    const el = canvasHostRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(() => {
      try {
        vizRef.current?.network?.redraw?.();
      } catch {
        // Ignore
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement === panelRef.current));
      setTimeout(() => {
        try {
          vizRef.current?.network?.redraw?.();
          vizRef.current?.network?.fit?.({ animation: { duration: 220 } });
        } catch {
          // Ignore
        }
      }, 80);
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const handleLoadOverview = useCallback(() => {
    setActiveLabel('ALL');
    setActiveRelType(null);
    setSearchText('');
    executeRequest({ type: 'overview' });
  }, [executeRequest]);

  const handleReload = useCallback(() => {
    executeRequest(lastRequestRef.current || { type: 'overview' });
  }, [executeRequest]);

  const handleSelectLabelFilter = useCallback(
    (label) => {
      setActiveRelType(null);
      setSearchText('');
      if (label === 'ALL') {
        setActiveLabel('ALL');
        executeRequest({ type: 'overview' });
      } else {
        setActiveLabel(label);
        executeRequest({ type: 'label', label });
      }
    },
    [executeRequest]
  );

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const q = searchText.trim();
    if (!q) {
      handleLoadOverview();
      return;
    }
    setActiveLabel('ALL');
    setActiveRelType(null);
    executeRequest({ type: 'search', q });
  };

  const handleRunCypher = (e) => {
    e?.preventDefault?.();
    const q = cypherInput.trim();
    if (!q) return;
    setActiveLabel('ALL');
    setActiveRelType(null);
    executeRequest({ type: 'cypher', cypher: q });
  };

  const handleExpandSelectedNode = () => {
    if (!selectedNode?.id || isExpanding) return;
    executeRequest({ type: 'expand', nodeId: selectedNode.id }, { append: true });
  };

  const handleZoomBy = (factor) => {
    const network = vizRef.current?.network;
    if (!network) return;
    const current = network.getScale() || 1;
    const next = Math.min(3.2, Math.max(0.22, current * factor));
    network.moveTo({ scale: next, animation: { duration: 200, easingFunction: 'easeInOutQuad' } });
    setZoom(Number(next.toFixed(2)));
  };

  const handleFitToScreen = () => {
    const network = vizRef.current?.network;
    if (!network) return;
    network.fit({ animation: { duration: 300, easingFunction: 'easeInOutQuad' } });
  };

  const handleToggleFreeze = () => {
    const next = !isFrozen;
    setIsFrozen(next);
    try {
      vizRef.current?.network?.setOptions?.({ physics: { enabled: !next } });
    } catch {
      // Ignore
    }
  };

  const handleToggleStabilize = () => {
    const viz = vizRef.current;
    if (!viz?.network) return;
    if (!isStabilized) {
      viz.stabilize();
      setIsStabilized(true);
    } else {
      setIsStabilized(false);
      setIsFrozen(false);
      viz.network.setOptions({ physics: { enabled: true } });
      viz.network.startSimulation();
    }
  };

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

  const statusBadge = isFrozen
    ? { label: t.kgStatusFrozen, color: 'text-[#2ec4b6] border-[#2ec4b6]/50' }
    : isStabilized
    ? { label: t.kgStatusPaused, color: 'text-[#f59e0b] border-[#f59e0b]/50' }
    : { label: t.kgStatusActive, color: 'text-[#4ade80] border-[#4ade80]/50' };

  return (
    <aside
      ref={panelRef}
      className={
        isFullscreen
          ? 'fixed inset-0 z-50 w-full h-full bg-[#191d2b] flex flex-col min-h-0'
          : 'fixed inset-0 z-40 lg:static lg:inset-auto w-full lg:w-[430px] xl:w-[475px] shrink-0 border-l border-[#2e364f] bg-[#191d2b] flex flex-col min-h-0 h-full'
      }
    >
      {/* Header */}
      <div className="px-4 py-3.5 min-h-[64px] border-b border-[#2e364f] flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h2 className="text-[15px] font-semibold leading-[1.2] text-[#f0e7d5] truncate">
              {t.kgTitle}
            </h2>
            <span className="px-1.5 py-0.5 rounded-[5px] bg-[#0d1018] border border-[#2e364f] text-[10px] font-mono text-[#2ec4b6] shrink-0">
              {directBolt ? 'Bolt' : 'Neo4j'}
            </span>
          </div>
          <div className="text-[12px] text-[#8d95ab] flex items-center gap-2 tabular-nums mt-0.5">
            <span>
              {nodeCount} {t.kgNodesLabel} · {edgeCount} {t.kgEdgesLabel}
            </span>
            <span className="font-mono text-[#2ec4b6]">{Math.round(zoom * 100)}%</span>
            {activeRelType && (
              <span className="font-mono text-[11px] text-[#e09f3e] truncate">[:{activeRelType}]</span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={handleReload}
            disabled={isLoading}
            title={t.kgReload}
            aria-label={t.kgReload}
            className="w-9 h-9 inline-flex items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#f0e7d5] hover:border-[#2ec4b6] transition-colors cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin text-[#2ec4b6]' : ''}`} />
          </button>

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

      {/* Search + Cypher Toggle Bar */}
      <form
        onSubmit={handleSearchSubmit}
        className="px-4 py-2.5 border-b border-[#2e364f] flex items-center gap-2"
      >
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-[#8d95ab] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder={t.kgSearchPlaceholder}
            className="w-full pl-8.5 pr-7 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#0d1018] text-[13px] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none focus:border-[#2ec4b6]"
          />
          {searchText && (
            <button
              type="button"
              onClick={() => {
                setSearchText('');
                handleLoadOverview();
              }}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-[#8d95ab] hover:text-[#f0e7d5] cursor-pointer"
              aria-label="Clear search"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => setCypherOpen((v) => !v)}
          title={t.kgCypherToggle}
          className={`px-2.5 py-1.5 rounded-[8px] border text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
            cypherOpen
              ? 'bg-[#2ec4b6]/20 border-[#2ec4b6] text-[#2ec4b6]'
              : 'bg-[#202638] border-[#2e364f] text-[#f0e7d5] hover:border-[#2ec4b6]'
          }`}
        >
          <Code2 className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Cypher</span>
        </button>

        <button
          type="button"
          onClick={handleLoadOverview}
          className="px-2.5 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#202638] text-[12px] font-medium text-[#f0e7d5] hover:border-[#e09f3e] cursor-pointer transition-colors"
        >
          Overview
        </button>
      </form>

      {/* Collapsible Cypher Query Editor */}
      {cypherOpen && (
        <form
          onSubmit={handleRunCypher}
          className="px-4 py-3 border-b border-[#2e364f] bg-[#141824] space-y-2.5"
        >
          <div className="flex flex-wrap gap-1.5">
            {CYPHER_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => {
                  setCypherInput(preset.cypher);
                  setActiveLabel('ALL');
                  setActiveRelType(null);
                  executeRequest({ type: 'cypher', cypher: preset.cypher });
                }}
                className={`px-2 py-1 rounded-[6px] border text-[11px] font-medium transition-colors cursor-pointer ${
                  activeCypher.trim() === preset.cypher.trim()
                    ? 'bg-[#e09f3e]/20 border-[#e09f3e] text-[#e09f3e]'
                    : 'bg-[#191d2b] border-[#2e364f] text-[#c7bfa8] hover:border-[#434e70] hover:text-[#f0e7d5]'
                }`}
              >
                {lang === 'en' ? preset.labelEn : preset.labelId}
              </button>
            ))}
          </div>

          <textarea
            rows={3}
            value={cypherInput}
            onChange={(e) => setCypherInput(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                handleRunCypher();
              }
            }}
            placeholder={t.kgCypherPlaceholder}
            spellCheck={false}
            className="w-full rounded-[8px] border border-[#2e364f] bg-[#0d1018] px-3 py-2 font-mono text-[12px] leading-[1.45] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none focus:border-[#2ec4b6] resize-y"
          />

          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] text-[#8d95ab] truncate">{t.kgCypherReadOnlyHint}</span>
            <button
              type="submit"
              disabled={isLoading || !cypherInput.trim()}
              className="btn-gold-primary py-1.5 px-3 text-[12px] cursor-pointer disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" />
              <span>{t.kgCypherRun}</span>
            </button>
          </div>
        </form>
      )}

      {/* Label Filter Strip */}
      <div className="px-4 py-2 border-b border-[#2e364f] bg-[#161a27] flex items-center gap-1.5 overflow-x-auto">
        <Filter className="w-3.5 h-3.5 text-[#8d95ab] shrink-0 mr-0.5" />
        <button
          type="button"
          onClick={() => handleSelectLabelFilter('ALL')}
          className={`px-2.5 py-1 rounded-[7px] border text-[11px] font-medium shrink-0 cursor-pointer transition-colors ${
            activeLabel === 'ALL' && !activeRelType
              ? 'bg-[#e09f3e] border-[#e09f3e] text-[#12151f]'
              : 'bg-[#202638] border-[#2e364f] text-[#c7bfa8] hover:border-[#434e70] hover:text-[#f0e7d5]'
          }`}
        >
          {t.kgAllLabels}
        </button>
        {availableLabels.map(({ label, count }) => {
          const isSelected = activeLabel === label;
          const color = LABEL_COLORS[label] || DEFAULT_NODE_COLOR;
          return (
            <button
              key={label}
              type="button"
              onClick={() => handleSelectLabelFilter(label)}
              className={`px-2.5 py-1 rounded-[7px] border text-[11px] font-medium shrink-0 inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
                isSelected
                  ? 'bg-[#202638] border-[#2ec4b6] text-[#f0e7d5]'
                  : 'bg-[#191d2b] border-[#2e364f] text-[#c7bfa8] hover:border-[#434e70] hover:text-[#f0e7d5]'
              }`}
            >
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: color }}
              />
              <span>{label}</span>
              {count !== null && count !== undefined && (
                <span className="font-mono text-[10px] text-[#8d95ab]">{count}</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Neovis.js Graph Canvas Surface */}
      <div
        ref={canvasHostRef}
        className="neovis-canvas-host relative flex-1 min-h-[260px] bg-[#0d1018] overflow-hidden select-none"
      >
        {/* Actual Neovis.js DOM mount point (always mounted so NeoVis instance persists) */}
        <div id={containerId} className="w-full h-full" />

        {/* Status & Hint Badges */}
        {nodeCount > 0 && !errorMsg && (
          <div className="pointer-events-none absolute top-3 left-3 z-20 flex items-center gap-2">
            <span
              className={`px-2.5 py-1 rounded-[6px] bg-[#191d2b]/95 border text-[11px] font-medium ${statusBadge.color}`}
            >
              {statusBadge.label}
            </span>
            <span className="hidden sm:inline-block px-2.5 py-1 rounded-[6px] bg-[#191d2b]/90 border border-[#2e364f] text-[11px] text-[#8d95ab]">
              {t.kgHint}
            </span>
          </div>
        )}

        {/* Loading Overlay */}
        {isLoading && (
          <div className="absolute inset-0 z-30 bg-[#0d1018]/80 backdrop-blur-[2px] flex flex-col items-center justify-center gap-3 p-6 text-center">
            <Loader2 className="w-7 h-7 text-[#2ec4b6] animate-spin" />
            <p className="text-[13px] font-medium text-[#f0e7d5]">{t.kgLoading}</p>
          </div>
        )}

        {/* Neo4j Connection / Cypher Error State */}
        {!isLoading && errorMsg && (
          <div className="absolute inset-0 z-30 bg-[#0d1018]/92 flex flex-col items-center justify-center p-6 text-center">
            <div className="codex-panel max-w-[340px] w-full p-5 space-y-3 border-[#f59e0b]/60">
              <div className="inline-flex items-center justify-center w-10 h-10 rounded-[10px] bg-[#f59e0b]/15 text-[#f59e0b] mx-auto">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div className="text-[14px] font-semibold text-[#f0e7d5]">{t.kgErrorTitle}</div>
              <p className="text-[12px] text-[#c7bfa8] leading-[1.5] break-words">{errorMsg}</p>
              <div className="flex items-center justify-center gap-2 pt-1">
                <button
                  type="button"
                  onClick={handleReload}
                  className="btn-gold-primary py-1.5 px-3.5 text-[12px] cursor-pointer"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>{t.kgRetry}</span>
                </button>
                <button
                  type="button"
                  onClick={handleLoadOverview}
                  className="btn-codex-ghost py-1.5 px-3.5 text-[12px] cursor-pointer"
                >
                  Overview
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Empty State */}
        {!isLoading && !errorMsg && nodeCount === 0 && (
          <div className="absolute inset-0 z-20 flex flex-col items-center justify-center p-6 text-center gap-3 bg-[#0d1018]/90">
            <p className="text-[13px] text-[#c7bfa8] max-w-[270px]">{t.kgEmpty}</p>
            <div className="flex flex-wrap items-center justify-center gap-2">
              <button
                type="button"
                onClick={handleLoadOverview}
                className="btn-codex-ghost py-2 px-4 text-[13px] cursor-pointer"
              >
                {t.kgLoadOverview}
              </button>
              <button
                type="button"
                onClick={() => setCypherOpen(true)}
                className="btn-codex-ghost py-2 px-3.5 text-[13px] cursor-pointer"
              >
                <Code2 className="w-3.5 h-3.5 text-[#2ec4b6]" />
                <span>Cypher</span>
              </button>
            </div>
          </div>
        )}

        {/* Interactive Graph Visualization Controls Dock */}
        {nodeCount > 0 && !errorMsg && (
          <div className="absolute bottom-3 left-1/2 -translate-x-1/2 z-20 flex items-center gap-1.5 px-2.5 py-1.5 rounded-[12px] bg-[#191d2b]/95 border border-[#2e364f] backdrop-blur-sm">
            <ControlButton onClick={() => handleZoomBy(0.8)} title={t.kgZoomOut}>
              <ZoomOut className="w-4 h-4" />
            </ControlButton>

            <ControlButton onClick={() => handleZoomBy(1.25)} title={t.kgZoomIn}>
              <ZoomIn className="w-4 h-4" />
            </ControlButton>

            <div className="w-px h-5 bg-[#2e364f] mx-0.5" />

            <ControlButton
              onClick={handleToggleFreeze}
              active={isFrozen}
              activeTone="teal"
              title={isFrozen ? t.kgUnfreeze : t.kgFreeze}
            >
              <Snowflake className="w-4 h-4" />
            </ControlButton>

            <ControlButton
              onClick={handleToggleStabilize}
              active={isStabilized}
              activeTone="amber"
              title={isStabilized ? t.kgResume : t.kgPause}
            >
              {isStabilized ? <Play className="w-4 h-4" /> : <Pause className="w-4 h-4" />}
            </ControlButton>

            <div className="w-px h-5 bg-[#2e364f] mx-0.5" />

            <ControlButton onClick={handleFitToScreen} title={t.kgFitScreen}>
              <Scan className="w-4 h-4" />
            </ControlButton>

            <ControlButton onClick={handleReload} title={t.kgReload} disabled={isLoading}>
              <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            </ControlButton>

            <ControlButton onClick={handleLoadOverview} title={t.kgReset}>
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
        <div className="border-t border-[#2e364f] bg-[#202638] p-4 max-h-[300px] scroll-area space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex flex-wrap gap-1.5 mb-1.5">
                {selectedNode.labels?.map((lbl) => (
                  <span
                    key={lbl}
                    className="px-2 py-0.5 rounded-[6px] text-[11px] font-semibold text-[#12151f]"
                    style={{ backgroundColor: LABEL_COLORS[lbl] || DEFAULT_NODE_COLOR }}
                  >
                    {lbl}
                  </span>
                ))}
              </div>
              <h3 className="font-codex text-[20px] leading-[1.2] text-[#f0e7d5] break-words">
                {selectedNode.display_name}
              </h3>
              <div className="text-[11px] font-mono text-[#8d95ab] truncate mt-0.5">
                ID: {selectedNode.id}
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                setSelectedNode(null);
                setRelatedEdges([]);
              }}
              className="p-1.5 rounded-[8px] hover:bg-[#191d2b] text-[#c7bfa8] cursor-pointer shrink-0"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            {onAskAboutNode && (
              <button
                type="button"
                onClick={() => onAskAboutNode(selectedNode)}
                className="btn-gold-primary py-2 px-3.5 text-[12px] cursor-pointer"
              >
                <MessageCircle className="w-3.5 h-3.5" />
                <span>{t.kgAskAboutNode}</span>
              </button>
            )}
            <button
              type="button"
              onClick={handleExpandSelectedNode}
              disabled={isExpanding}
              className="btn-codex-ghost py-2 px-3.5 text-[12px] cursor-pointer disabled:opacity-50"
            >
              {isExpanding ? (
                <Loader2 className="w-3.5 h-3.5 text-[#2ec4b6] animate-spin" />
              ) : (
                <Expand className="w-3.5 h-3.5 text-[#2ec4b6]" />
              )}
              <span>{isExpanding ? t.kgExpanding : t.kgExpandNeighbors}</span>
            </button>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1">
              {t.kgProperties}
            </div>
            {Object.keys(selectedNode.properties || {}).length === 0 ? (
              <p className="text-[12px] text-[#8d95ab]">{t.kgNoProperties}</p>
            ) : (
              <div className="space-y-1 text-[12px]">
                {Object.entries(selectedNode.properties || {}).map(([k, v]) => (
                  <div
                    key={k}
                    className="grid grid-cols-[110px_1fr] gap-2 py-1 border-b border-[#2e364f]/70 last:border-none"
                  >
                    <span className="font-medium text-[#c7bfa8] truncate">{k}</span>
                    <span className="text-[#f0e7d5] break-words">
                      {Array.isArray(v)
                        ? v.join(', ')
                        : typeof v === 'object' && v !== null
                        ? JSON.stringify(v)
                        : String(v)}
                    </span>
                  </div>
                ))}
              </div>
            )}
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
                    onClick={() => focusNeovisNodeById(re.otherNeovisId)}
                    className="w-full text-left flex items-center justify-between px-3 py-1.5 rounded-[8px] hover:bg-[#191d2b] cursor-pointer"
                  >
                    <span className="text-[#c7bfa8] truncate pr-2">
                      <span className="font-mono text-[#2ec4b6]">
                        {re.direction} {re.type}
                      </span>{' '}
                      <span className="text-[#f0e7d5]">{re.otherName}</span>
                    </span>
                    <span className="text-[11px] text-[#8d95ab] shrink-0">{re.otherLabel}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Selected Relationship Detail Drawer */}
      {!selectedNode && selectedEdge && (
        <div className="border-t border-[#2e364f] bg-[#202638] p-4 max-h-[260px] scroll-area space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1">
                {t.kgRelDetailTitle}
              </div>
              <span
                className="inline-block px-2.5 py-0.5 rounded-[6px] font-mono text-[12px] font-semibold bg-[#0d1018] border border-[#2e364f]"
                style={{ color: RELATIONSHIP_COLORS[selectedEdge.type] || '#2ec4b6' }}
              >
                [:{selectedEdge.type}]
              </span>
              <div className="text-[11px] font-mono text-[#8d95ab] truncate mt-1">
                ID: {selectedEdge.id}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setSelectedEdge(null)}
              className="p-1.5 rounded-[8px] hover:bg-[#191d2b] text-[#c7bfa8] cursor-pointer shrink-0"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1.5">
              {t.kgRelDirection}
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[12px]">
              <button
                type="button"
                onClick={() => selectedEdge.fromNode && focusNeovisNodeById(selectedEdge.fromId)}
                className="px-2.5 py-1 rounded-[7px] bg-[#191d2b] border border-[#2e364f] hover:border-[#e09f3e] text-[#f0e7d5] cursor-pointer transition-colors"
              >
                {selectedEdge.fromNode?.display_name || String(selectedEdge.fromId)}
              </button>
              <ArrowRight className="w-3.5 h-3.5 text-[#2ec4b6] shrink-0" />
              <button
                type="button"
                onClick={() => selectedEdge.toNode && focusNeovisNodeById(selectedEdge.toId)}
                className="px-2.5 py-1 rounded-[7px] bg-[#191d2b] border border-[#2e364f] hover:border-[#e09f3e] text-[#f0e7d5] cursor-pointer transition-colors"
              >
                {selectedEdge.toNode?.display_name || String(selectedEdge.toId)}
              </button>
            </div>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab] mb-1">
              {t.kgRelProperties}
            </div>
            {Object.keys(selectedEdge.properties || {}).length === 0 ? (
              <p className="text-[12px] text-[#8d95ab]">{t.kgRelNoProperties}</p>
            ) : (
              <div className="space-y-1 text-[12px]">
                {Object.entries(selectedEdge.properties || {}).map(([k, v]) => (
                  <div
                    key={k}
                    className="grid grid-cols-[110px_1fr] gap-2 py-1 border-b border-[#2e364f]/70 last:border-none"
                  >
                    <span className="font-medium text-[#c7bfa8] truncate">{k}</span>
                    <span className="text-[#f0e7d5] break-words">
                      {Array.isArray(v)
                        ? v.join(', ')
                        : typeof v === 'object' && v !== null
                        ? JSON.stringify(v)
                        : String(v)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}
