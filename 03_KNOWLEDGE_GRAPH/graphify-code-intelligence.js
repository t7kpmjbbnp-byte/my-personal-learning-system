(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.SachTroiGraphify = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const STRUCTURAL_RELATIONS = new Set(["contains", "method"]);

  function normalizePath(value) {
    return String(value || "")
      .replace(/\\/g, "/")
      .replace(/^\.\//, "")
      .replace(/\/+/g, "/")
      .replace(/^\//, "");
  }


  const CODE_EXTENSIONS = new Set([
    ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".py", ".go", ".rs",
    ".java", ".kt", ".kts", ".scala", ".cs", ".fs", ".vb", ".php", ".rb",
    ".swift", ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".mm", ".sh",
    ".bash", ".zsh", ".ps1", ".psm1", ".dart", ".lua", ".pl", ".pm",
    ".ex", ".exs", ".erl", ".hrl", ".hs", ".lhs", ".ml", ".mli", ".clj",
    ".cljs", ".cljc", ".groovy", ".gvy", ".gradle", ".vue", ".svelte",
    ".html", ".css", ".scss", ".less", ".sql",
  ]);

  function isCodePath(value) {
    const path = normalizePath(value).toLowerCase();
    const name = path.slice(path.lastIndexOf("/") + 1);
    const dot = name.lastIndexOf(".");
    return dot >= 0 && CODE_EXTENSIONS.has(name.slice(dot));
  }

  function endpointId(value) {
    if (value && typeof value === "object") {
      return String(value.id ?? value.name ?? "");
    }
    return String(value ?? "");
  }

  function normalizeGraphifyGraph(graph) {
    if (!graph || typeof graph !== "object") {
      throw new TypeError("Graphify graph must be an object");
    }
    const rawNodes = Array.isArray(graph.nodes) ? graph.nodes : [];
    const rawLinks = Array.isArray(graph.links)
      ? graph.links
      : Array.isArray(graph.edges) ? graph.edges : [];
    if (!rawNodes.length) throw new Error("Graphify graph has no nodes");

    const seen = new Set();
    const nodes = rawNodes.map((raw, index) => {
      if (!raw || typeof raw !== "object") {
        throw new TypeError("Graphify node " + index + " is invalid");
      }
      const id = String(raw.id ?? raw.name ?? "");
      if (!id) throw new Error("Graphify node " + index + " has no id");
      if (seen.has(id)) throw new Error("Duplicate Graphify node id: " + id);
      seen.add(id);
      return {
        id,
        label: String(raw.label ?? raw.name ?? raw.id),
        sourceFile: normalizePath(raw.source_file ?? raw.file_path ?? raw.file ?? raw.path),
        sourceLocation: String(raw.source_location ?? raw.location ?? ""),
        fileType: String(raw.file_type ?? raw.fileType ?? "unknown").toLowerCase(),
        nodeType: String(raw.type ?? raw.node_type ?? ""),
        community: raw.community ?? null,
        communityName: String(raw.community_name ?? raw.communityName ?? ""),
        raw,
      };
    });

    const byId = new Map(nodes.map(node => [node.id, node]));
    const links = rawLinks.flatMap((raw, index) => {
      if (!raw || typeof raw !== "object") return [];
      const source = endpointId(raw.source ?? raw.from);
      const target = endpointId(raw.target ?? raw.to);
      if (!byId.has(source) || !byId.has(target)) return [];
      return [{
        source,
        target,
        relation: String(raw.relation ?? raw.type ?? raw.label ?? "unknown"),
        confidence: String(raw.confidence ?? "UNKNOWN").toUpperCase(),
        confidenceScore: Number.isFinite(Number(raw.confidence_score))
          ? Number(raw.confidence_score) : null,
        sourceFile: normalizePath(raw.source_file ?? ""),
        sourceLocation: String(raw.source_location ?? ""),
        index,
        raw,
      }];
    });

    return {
      nodes,
      links,
      byId,
      meta: {
        builtAtCommit: String(graph.built_at_commit ?? graph.commit_sha ?? ""),
        generatedAt: String(graph.generated_at ?? graph.generatedAt ?? ""),
        graphVersion: String(graph.graphify_version ?? graph.version ?? (graph.graph && graph.graph.graphify_version) ?? ""),
      },
    };
  }

  function addRelation(groupMap, file, relation, confidence) {
    let group = groupMap.get(file);
    if (!group) {
      group = { file, count: 0, relations: {}, evidence: {} };
      groupMap.set(file, group);
    }
    group.count += 1;
    group.relations[relation] = (group.relations[relation] || 0) + 1;
    group.evidence[confidence] = (group.evidence[confidence] || 0) + 1;
  }

  function sortedGroups(groupMap) {
    return [...groupMap.values()].sort((a, b) =>
      b.count - a.count || a.file.localeCompare(b.file)
    );
  }

  function analyzeComponentFiles(filePaths, normalizedGraph, options = {}) {
    const graph = normalizedGraph && normalizedGraph.byId instanceof Map
      ? normalizedGraph
      : normalizeGraphifyGraph(normalizedGraph);
    const declaredFiles = [...new Set((Array.isArray(filePaths) ? filePaths : [])
      .map(normalizePath).filter(Boolean))].sort();
    const codeNodes = graph.nodes.filter(node =>
      node.fileType === "code" && node.sourceFile
    );
    const indexedFiles = new Set(codeNodes.map(node => node.sourceFile));
    const mappedFiles = declaredFiles.filter(file => indexedFiles.has(file));
    const unmappedFiles = declaredFiles.filter(file => !indexedFiles.has(file));
    const componentFileSet = new Set(mappedFiles);
    const componentNodes = codeNodes.filter(node => componentFileSet.has(node.sourceFile));
    const dependencyGroups = new Map();
    const dependentGroups = new Map();
    const relationCounts = {};

    for (const link of graph.links) {
      if (STRUCTURAL_RELATIONS.has(link.relation.toLowerCase())) continue;
      const sourceNode = graph.byId.get(link.source);
      const targetNode = graph.byId.get(link.target);
      const sourceFile = sourceNode?.sourceFile;
      const targetFile = targetNode?.sourceFile;
      if (!sourceFile || !targetFile || sourceFile === targetFile) continue;
      relationCounts[link.relation] = (relationCounts[link.relation] || 0) + 1;

      if (componentFileSet.has(sourceFile) && !componentFileSet.has(targetFile)) {
        addRelation(dependencyGroups, targetFile, link.relation, link.confidence);
      }
      if (!componentFileSet.has(sourceFile) && componentFileSet.has(targetFile)) {
        addRelation(dependentGroups, sourceFile, link.relation, link.confidence);
      }
    }

    const communities = {};
    for (const node of componentNodes) {
      const key = node.communityName || (node.community === null ? "Unknown" : "Community " + node.community);
      communities[key] = (communities[key] || 0) + 1;
    }

    const evidenceStatus = !declaredFiles.length
      ? "no-source-files"
      : !mappedFiles.length ? "unindexed"
      : unmappedFiles.length ? "partial" : "complete";

    return {
      declaredFiles,
      mappedFiles,
      unmappedFiles,
      symbolCount: componentNodes.length,
      symbols: componentNodes,
      communities,
      directDependencies: sortedGroups(dependencyGroups),
      directDependents: sortedGroups(dependentGroups),
      relationCounts,
      evidenceStatus,
      builtAtCommit: graph.meta.builtAtCommit,
      limit: Number.isInteger(options.limit) && options.limit > 0 ? options.limit : 8,
    };
  }

  function sourceUrl(repoUrl, commitSha, sourceFile, sourceLocation) {
    const base = String(repoUrl || "").replace(/\/+$/, "");
    const commit = String(commitSha || "").trim();
    const file = normalizePath(sourceFile);
    if (!base || !commit || !file || file.split("/").includes("..")) return null;
    const encodedPath = file.split("/").map(segment => encodeURIComponent(segment)).join("/");
    const lineMatch = String(sourceLocation || "").match(/(?:^|[^0-9])L?(\d+)/i);
    const anchor = lineMatch ? "#L" + lineMatch[1] : "";
    return base + "/blob/" + encodeURIComponent(commit) + "/" + encodedPath + anchor;
  }

  return {
    normalizeGraphifyGraph,
    analyzeComponentFiles,
    sourceUrl,
    normalizePath,
    isCodePath,
  };
});
