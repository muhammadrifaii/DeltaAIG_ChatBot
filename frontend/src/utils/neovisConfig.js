import NeoVisPkg from 'neovis.js';

export const NeoVisClass = NeoVisPkg?.default || NeoVisPkg?.NeoVis || NeoVisPkg;
export const NEOVIS_ADVANCED_CONFIG =
  NeoVisPkg?.NEOVIS_ADVANCED_CONFIG || NeoVisClass?.NEOVIS_ADVANCED_CONFIG;
export const NEOVIS_DEFAULT_CONFIG =
  NeoVisPkg?.NEOVIS_DEFAULT_CONFIG || NeoVisClass?.NEOVIS_DEFAULT_CONFIG;
export const NeoVisEvents = NeoVisPkg?.NeoVisEvents || {
  CompletionEvent: 'completed',
  ClickNodeEvent: 'clickNode',
  ClickEdgeEvent: 'clickEdge',
  ErrorEvent: 'error',
};

export const DEFAULT_OVERVIEW_CYPHER =
  'MATCH (a)-[r]->(b)\n' +
  'WHERE (a:Hero OR a:Chapter OR a:Route OR a:Boss)\n' +
  '  AND (b:Chapter OR b:Hero OR b:Boss OR b:Spell OR b:RouteStage)\n' +
  'RETURN a, r, b\n' +
  'LIMIT 65';

export const CYPHER_PRESETS = [
  {
    id: 'overview',
    labelId: 'Ikhtisar Inti',
    labelEn: 'Core Overview',
    cypher: DEFAULT_OVERVIEW_CYPHER,
  },
  {
    id: 'all-sample',
    labelId: 'Semua Node (80)',
    labelEn: 'All Nodes (80)',
    cypher: 'MATCH (n)\nOPTIONAL MATCH (n)-[r]->(m)\nRETURN n, r, m\nLIMIT 80',
  },
  {
    id: 'heroes-spells',
    labelId: 'Hero & Spell',
    labelEn: 'Heroes & Spells',
    cypher: 'MATCH (h:Hero)-[r]-(x)\nRETURN h, r, x\nLIMIT 70',
  },
  {
    id: 'bosses',
    labelId: 'Boss & Relasi',
    labelEn: 'Bosses & Relations',
    cypher: 'MATCH (b:Boss)-[r]-(x)\nRETURN b, r, x\nLIMIT 75',
  },
  {
    id: 'routes',
    labelId: 'Rute & Tahapan',
    labelEn: 'Routes & Stages',
    cypher: 'MATCH (rt:Route)-[r]-(x)\nRETURN rt, r, x\nLIMIT 75',
  },
  {
    id: 'worlds-puzzles',
    labelId: 'DarkWorld & Puzzle',
    labelEn: 'DarkWorld & Puzzles',
    cypher: 'MATCH (d:DarkWorld)-[r]-(x)\nRETURN d, r, x\nLIMIT 75',
  },
];

export const LABEL_COLORS = {
  Hero: '#e09f3e',
  Boss: '#f43f5e',
  Enemy: '#fb7185',
  DarkWorldNPC: '#4ade80',
  LightWorldNPC: '#34d399',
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

export const LABEL_BASE_SIZES = {
  Chapter: 26,
  Hero: 24,
  Boss: 23,
  Route: 22,
  DarkWorld: 20,
  LightWorld: 19,
  DarkWorldNPC: 18,
  LightWorldNPC: 18,
  Enemy: 18,
  RouteStage: 17,
  Puzzle: 17,
  Spell: 16,
  Item: 16,
  Lore: 16,
  OST: 15,
};

export const RELATIONSHIP_COLORS = {
  CAN_CAST: '#a78bfa',
  FRIEND_OF: '#4ade80',
  FAMILY_OF: '#fbbf24',
  MANIFESTS_AS: '#f472b6',
  ENTERED_DARK_WORLD: '#38bdf8',
  DROPS: '#2ec4b6',
  REWARDS: '#2ec4b6',
  SELLS: '#34d399',
  CRAFTS: '#2ec4b6',
  CRAFTED_FROM: '#2ec4b6',
  REQUIRES_ITEM: '#fb923c',
  RECRUITS: '#4ade80',
  GIVES: '#2ec4b6',
  APPEARS_IN: '#e09f3e',
  LOCATED_IN: '#38bdf8',
  HAS_THEME: '#c7bfa8',
  HAS_STAGE: '#fbbf24',
  NEXT_STAGE: '#fdba74',
  PLAYS_IN: '#c7bfa8',
};

const LABEL_PRIORITY = [
  'Chapter',
  'Hero',
  'Boss',
  'Route',
  'RouteStage',
  'Enemy',
  'DarkWorld',
  'LightWorld',
  'Puzzle',
  'Spell',
  'Item',
  'Lore',
  'OST',
  'DarkWorldNPC',
  'LightWorldNPC',
];

export function pickPrimaryLabel(labels = []) {
  if (!Array.isArray(labels) || labels.length === 0) return 'Node';
  for (const preferred of LABEL_PRIORITY) {
    if (labels.includes(preferred)) return preferred;
  }
  return labels[0];
}

export const DEFAULT_NODE_COLOR = '#e09f3e';
export const DEFAULT_EDGE_COLOR = '#434e70';

export function isDirectBoltMode() {
  return (
    String(import.meta.env.VITE_NEOVIS_CONNECTION_MODE || 'proxy').toLowerCase() === 'direct' &&
    Boolean(import.meta.env.VITE_NEO4J_URI)
  );
}

export function getDirectBoltConfig() {
  return {
    serverUrl: import.meta.env.VITE_NEO4J_URI || 'bolt://localhost:7687',
    serverUser: import.meta.env.VITE_NEO4J_USER || 'neo4j',
    serverPassword: import.meta.env.VITE_NEO4J_PASSWORD || '',
    serverDatabase: import.meta.env.VITE_NEO4J_DATABASE || 'neo4j',
  };
}

export function unwrapNeo4jValue(val) {
  if (val === null || val === undefined) return val;
  if (typeof val === 'object') {
    if (typeof val.toNumber === 'function') {
      try {
        return val.toNumber();
      } catch {
        return val.toString();
      }
    }
    if ('low' in val && 'high' in val && Object.keys(val).length === 2) {
      return val.high === 0 ? val.low : Number(val.high) * 4294967296 + (val.low >>> 0);
    }
    if (Array.isArray(val)) {
      return val.map(unwrapNeo4jValue);
    }
  }
  return val;
}

export function extractCleanProperties(props = {}) {
  const out = {};
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === '') continue;
    out[k] = unwrapNeo4jValue(v);
  }
  return out;
}

export function formatNodeDisplayName(labels = [], rawProps = {}) {
  const props = extractCleanProperties(rawProps);
  if (labels.includes('Chapter') && props.number !== undefined && props.number !== null) {
    const title = props.title || '';
    return `Chapter ${props.number}${title ? `: ${title}` : ''}`;
  }
  for (const key of ['name', 'title', 'stage_name']) {
    const val = props[key];
    if (val) {
      if (labels.includes('DarkWorld') && props.region && String(val) === 'Cliffs') {
        return `${val} (${props.region})`;
      }
      return String(val);
    }
  }
  return labels.length > 0 ? labels.join(':') : 'Node';
}

export function truncateCaption(text, maxLen = 22) {
  const str = String(text || '');
  return str.length > maxLen ? `${str.slice(0, maxLen - 1)}…` : str;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function buildNodeTooltip(neo4jNode) {
  const labels = neo4jNode?.labels || [];
  const props = extractCleanProperties(neo4jNode?.properties || {});
  const displayName = formatNodeDisplayName(labels, props);
  const primary = pickPrimaryLabel(labels);
  const color = LABEL_COLORS[primary] || DEFAULT_NODE_COLOR;

  const previewKeys = Object.keys(props)
    .filter((k) => !['name', 'title', 'stage_name'].includes(k))
    .slice(0, 4);

  const div = document.createElement('div');
  div.className = 'neovis-codex-tooltip';
  div.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
      <span style="display:inline-block;width:8px;height:8px;border-radius:999px;background:${color};"></span>
      <span style="font-size:10px;font-weight:700;letter-spacing:0.05em;text-transform:uppercase;color:${color};">
        ${escapeHtml(labels.join(' : ') || 'Node')}
      </span>
    </div>
    <div style="font-size:13px;font-weight:600;color:#f0e7d5;margin-bottom:${previewKeys.length ? '6px' : '0'};">
      ${escapeHtml(displayName)}
    </div>
    ${previewKeys
      .map((k) => {
        const raw = Array.isArray(props[k]) ? props[k].join(', ') : String(props[k]);
        const val = raw.length > 72 ? `${raw.slice(0, 71)}…` : raw;
        return `<div style="font-size:11px;line-height:1.4;color:#c7bfa8;"><strong style="color:#8d95ab;">${escapeHtml(k)}:</strong> ${escapeHtml(val)}</div>`;
      })
      .join('')}
  `;
  return div;
}

export function buildEdgeTooltip(neo4jRel) {
  const type = neo4jRel?.type || 'RELATED';
  const props = extractCleanProperties(neo4jRel?.properties || {});
  const color = RELATIONSHIP_COLORS[type] || '#2ec4b6';
  const entries = Object.entries(props).slice(0, 5);

  const div = document.createElement('div');
  div.className = 'neovis-codex-tooltip';
  div.innerHTML = `
    <div style="font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:600;color:${color};margin-bottom:${entries.length ? '4px' : '0'};">
      [:${escapeHtml(type)}]
    </div>
    ${entries
      .map(([k, v]) => {
        const raw = Array.isArray(v) ? v.join(', ') : String(v);
        const val = raw.length > 72 ? `${raw.slice(0, 71)}…` : raw;
        return `<div style="font-size:11px;line-height:1.4;color:#c7bfa8;"><strong style="color:#8d95ab;">${escapeHtml(k)}:</strong> ${escapeHtml(val)}</div>`;
      })
      .join('')}
  `;
  return div;
}

export function computeNodeSize(neo4jNode) {
  const primary = pickPrimaryLabel(neo4jNode?.labels || []);
  const base = LABEL_BASE_SIZES[primary] || 18;
  const props = extractCleanProperties(neo4jNode?.properties || {});
  const numericHint = props.pagerank ?? props.degree ?? props.weight;
  if (typeof numericHint === 'number' && Number.isFinite(numericHint) && numericHint > 0) {
    return Math.min(34, Math.max(14, base + Math.log1p(numericHint) * 2.5));
  }
  return base;
}

export function computeEdgeWidth(neo4jRel) {
  const props = extractCleanProperties(neo4jRel?.properties || {});
  const w = props.weight ?? props.strength;
  if (typeof w === 'number' && Number.isFinite(w) && w > 0) {
    return Math.min(5, Math.max(1.4, 1.2 + Math.log1p(w)));
  }
  const type = neo4jRel?.type || '';
  if (type === 'CHANGES_FINAL_BOSS_TO' || type === 'DROPS') return 2.2;
  return 1.6;
}

function makeNodeColorConfig(hex) {
  return {
    background: hex,
    border: '#0d1018',
    highlight: {
      background: hex,
      border: '#2ec4b6',
    },
    hover: {
      background: hex,
      border: '#f0e7d5',
    },
  };
}

export function buildNeovisLabelsConfig() {
  const defaultLabel = {
    [NEOVIS_ADVANCED_CONFIG]: {
      static: {
        shape: 'dot',
        borderWidth: 2.5,
        borderWidthSelected: 3.5,
        font: {
          color: '#f0e7d5',
          size: 12,
          face: 'Figtree, system-ui, sans-serif',
          strokeWidth: 3.5,
          strokeColor: '#0d1018',
          vadjust: 2,
        },
      },
      function: {
        label: (node) => truncateCaption(formatNodeDisplayName(node.labels || [], node.properties || {})),
        title: (node) => buildNodeTooltip(node),
        size: (node) => computeNodeSize(node),
        color: (node) => {
          const primary = pickPrimaryLabel(node?.labels || []);
          return makeNodeColorConfig(LABEL_COLORS[primary] || DEFAULT_NODE_COLOR);
        },
      },
    },
  };

  const labelsConfig = {
    [NEOVIS_DEFAULT_CONFIG]: defaultLabel,
  };

  for (const [labelName, hex] of Object.entries(LABEL_COLORS)) {
    labelsConfig[labelName] = {
      [NEOVIS_ADVANCED_CONFIG]: {
        static: {
          color: makeNodeColorConfig(hex),
        },
      },
    };
  }

  return labelsConfig;
}

export function buildNeovisRelationshipsConfig() {
  const defaultRel = {
    [NEOVIS_ADVANCED_CONFIG]: {
      static: {
        arrows: {
          to: {
            enabled: true,
            scaleFactor: 0.65,
          },
        },
        font: {
          color: '#9aa3ba',
          size: 9.5,
          face: 'JetBrains Mono, monospace',
          strokeWidth: 3,
          strokeColor: '#0d1018',
          align: 'middle',
        },
      },
      function: {
        label: (rel) => rel?.type || '',
        title: (rel) => buildEdgeTooltip(rel),
        width: (rel) => computeEdgeWidth(rel),
        color: (rel) => {
          const base = RELATIONSHIP_COLORS[rel?.type] || DEFAULT_EDGE_COLOR;
          return {
            color: base,
            highlight: '#2ec4b6',
            hover: '#e09f3e',
            opacity: 0.84,
          };
        },
      },
    },
  };

  const relConfig = {
    [NEOVIS_DEFAULT_CONFIG]: defaultRel,
  };

  for (const [relType, hex] of Object.entries(RELATIONSHIP_COLORS)) {
    relConfig[relType] = {
      [NEOVIS_ADVANCED_CONFIG]: {
        static: {
          color: {
            color: hex,
            highlight: '#2ec4b6',
            hover: '#e09f3e',
            opacity: 0.88,
          },
        },
      },
    };
  }

  return relConfig;
}

export function buildNeovisVisConfig() {
  return {
    autoResize: true,
    nodes: {
      shape: 'dot',
      borderWidth: 2.5,
      borderWidthSelected: 3.5,
      shadow: {
        enabled: true,
        color: 'rgba(0, 0, 0, 0.45)',
        size: 8,
        x: 0,
        y: 2,
      },
      font: {
        color: '#f0e7d5',
        size: 12,
        face: 'Figtree, system-ui, sans-serif',
        strokeWidth: 3.5,
        strokeColor: '#0d1018',
      },
    },
    edges: {
      arrows: {
        to: {
          enabled: true,
          scaleFactor: 0.65,
        },
      },
      smooth: {
        enabled: true,
        type: 'dynamic',
        roundness: 0.35,
      },
      selectionWidth: 1.8,
      hoverWidth: 1.5,
      font: {
        color: '#9aa3ba',
        size: 9.5,
        face: 'JetBrains Mono, monospace',
        strokeWidth: 3,
        strokeColor: '#0d1018',
        align: 'middle',
      },
    },
    layout: {
      improvedLayout: true,
      hierarchical: {
        enabled: false,
      },
    },
    physics: {
      enabled: true,
      solver: 'barnesHut',
      barnesHut: {
        gravitationalConstant: -4200,
        centralGravity: 0.28,
        springLength: 135,
        springConstant: 0.045,
        damping: 0.16,
        avoidOverlap: 0.35,
      },
      adaptiveTimestep: true,
      stabilization: {
        enabled: true,
        iterations: 160,
        updateInterval: 25,
        fit: true,
      },
    },
    interaction: {
      hover: true,
      hoverConnectedEdges: true,
      selectConnectedEdges: true,
      tooltipDelay: 180,
      dragNodes: true,
      dragView: true,
      zoomView: true,
      zoomSpeed: 0.85,
      navigationButtons: false,
      keyboard: false,
    },
  };
}

export function createNeovisConfig({ containerId, dataFunction, initialCypher = DEFAULT_OVERVIEW_CYPHER }) {
  const baseConfig = {
    containerId,
    consoleDebug: false,
    groupAsLabel: false,
    labels: buildNeovisLabelsConfig(),
    relationships: buildNeovisRelationshipsConfig(),
    visConfig: buildNeovisVisConfig(),
  };

  if (isDirectBoltMode() && !dataFunction) {
    const bolt = getDirectBoltConfig();
    return {
      ...baseConfig,
      serverDatabase: bolt.serverDatabase,
      neo4j: {
        serverUrl: bolt.serverUrl,
        serverUser: bolt.serverUser,
        serverPassword: bolt.serverPassword,
        driverConfig: {
          disableLosslessIntegers: true,
        },
      },
      initialCypher,
    };
  }

  return {
    ...baseConfig,
    dataFunction: dataFunction || (async () => []),
  };
}

export function hashToIntId(str) {
  const raw = String(str || '');
  const tail = raw.split(':').pop();
  if (tail && /^-?\d+$/.test(tail)) {
    const parsed = Number.parseInt(tail, 10);
    if (Number.isSafeInteger(parsed)) return parsed;
  }
  let h = 2166136261;
  for (let i = 0; i < raw.length; i++) {
    h ^= raw.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) & 0x7fffffff;
}

export function convertSnapshotToNeovisPayload(graphSnapshot) {
  const nodes = graphSnapshot?.nodes || [];
  const edges = graphSnapshot?.edges || [];
  const nodeElemMap = {};
  const edgeElemMap = {};
  const byElementId = {};
  const labelsSet = new Set();
  const relTypesSet = new Set();
  const nodeRecordByElem = new Map();

  for (const n of nodes) {
    const intId = hashToIntId(n.id);
    nodeElemMap[String(intId)] = n.id;
    byElementId[n.id] = String(intId);
    (n.labels || []).forEach((l) => labelsSet.add(l));
    nodeRecordByElem.set(n.id, {
      identity: { low: intId, high: 0 },
      labels: n.labels || (n.primary_label ? [n.primary_label] : ['Node']),
      properties: n.properties || {},
      elementId: n.id,
    });
  }

  const records = [];
  const coveredNodeElems = new Set();

  for (const e of edges) {
    const src = nodeRecordByElem.get(e.source);
    const dst = nodeRecordByElem.get(e.target);
    if (!src || !dst) continue;
    const edgeIntId = hashToIntId(e.id);
    edgeElemMap[String(edgeIntId)] = e.id;
    relTypesSet.add(e.type || 'RELATED');
    coveredNodeElems.add(e.source);
    coveredNodeElems.add(e.target);

    const relObj = {
      identity: { low: edgeIntId, high: 0 },
      start: src.identity,
      end: dst.identity,
      type: e.type || 'RELATED',
      properties: e.properties || {},
      elementId: e.id,
      startNodeElementId: e.source,
      endNodeElementId: e.target,
    };

    records.push({
      keys: ['n', 'r', 'm'],
      length: 3,
      _fields: [src, relObj, dst],
      _fieldLookup: { n: 0, r: 1, m: 2 },
    });
  }

  for (const [elemId, nodeObj] of nodeRecordByElem.entries()) {
    if (!coveredNodeElems.has(elemId)) {
      records.push({
        keys: ['n'],
        length: 1,
        _fields: [nodeObj],
        _fieldLookup: { n: 0 },
      });
    }
  }

  return {
    records,
    element_id_map: {
      nodes: nodeElemMap,
      edges: edgeElemMap,
      by_element_id: byElementId,
    },
    stats: {
      record_count: records.length,
      node_count: nodes.length,
      edge_count: edges.length,
      labels: [...labelsSet].sort(),
      relationship_types: [...relTypesSet].sort(),
    },
    cypher: graphSnapshot?.cypher || '',
  };
}

export function normalizeSelectedNeovisNode(neovisNode, elementIdMap = {}) {
  if (!neovisNode) return null;
  const raw = neovisNode.raw || {};
  const labels = raw.labels || [];
  const properties = extractCleanProperties(raw.properties || {});
  const neovisId = neovisNode.id;
  const elementId =
    raw.elementId ||
    elementIdMap?.nodes?.[String(neovisId)] ||
    String(neovisId);

  return {
    neovisId,
    id: elementId,
    labels,
    primary_label: pickPrimaryLabel(labels),
    display_name: formatNodeDisplayName(labels, properties),
    properties,
  };
}

export function normalizeSelectedNeovisEdge(neovisEdge, neovisNodesDataSet, elementIdMap = {}) {
  if (!neovisEdge) return null;
  const raw = neovisEdge.raw || {};
  const properties = extractCleanProperties(raw.properties || {});
  const neovisId = neovisEdge.id;
  const elementId =
    raw.elementId ||
    elementIdMap?.edges?.[String(neovisId)] ||
    String(neovisId);

  const fromNode = neovisNodesDataSet?.get?.(neovisEdge.from);
  const toNode = neovisNodesDataSet?.get?.(neovisEdge.to);

  return {
    neovisId,
    id: elementId,
    type: raw.type || neovisEdge.label || 'RELATED',
    fromId: neovisEdge.from,
    toId: neovisEdge.to,
    fromNode: fromNode ? normalizeSelectedNeovisNode(fromNode, elementIdMap) : null,
    toNode: toNode ? normalizeSelectedNeovisNode(toNode, elementIdMap) : null,
    properties,
  };
}
