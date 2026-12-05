const test = require("node:test");
const assert = require("node:assert/strict");
const {
  normalizeGraphifyGraph,
  analyzeComponentFiles,
  sourceUrl,
  isCodePath,
} = require("../03_KNOWLEDGE_GRAPH/graphify-code-intelligence.js");

const fixture = {
  built_at_commit: "0123456789abcdef0123456789abcdef01234567",
  graph: { schema_version: 1, graphify_version: "0.9.124" },
  nodes: [
    { id: "auth_login", label: "login()", source_file: "src/auth.js", source_location: "L12", file_type: "code", community: 3, community_name: "Community 3" },
    { id: "auth_validate", label: "validate()", source_file: "src/auth.js", source_location: "L31", file_type: "code", community: 3, community_name: "Community 3" },
    { id: "api_login", label: "loginRoute()", source_file: "src/routes.js", source_location: "L8", file_type: "code", community: 8, community_name: "Community 8" },
    { id: "auth_docs", label: "Auth overview", source_file: "docs/auth.md", source_location: "L4", file_type: "concept", community: 3, community_name: "Community 3" },
  ],
  links: [
    { source: "api_login", target: "auth_login", relation: "calls", confidence: "EXTRACTED", confidence_score: 1, source_file: "src/routes.js", source_location: "L10" },
    { source: { id: "auth_login" }, target: { id: "auth_validate" }, relation: "contains", confidence: "EXTRACTED", confidence_score: 1 },
    { source: "auth_validate", target: "api_login", relation: "references", confidence: "INFERRED", confidence_score: 0.72 },
    { source: "missing", target: "auth_login", relation: "calls", confidence: "EXTRACTED" },
  ],
};

test("normalizes Graphify native source, community, relation and confidence fields", () => {
  const graph = normalizeGraphifyGraph(fixture);
  assert.equal(graph.nodes.length, 4);
  assert.equal(graph.links.length, 3);
  assert.equal(graph.byId.get("auth_login").sourceFile, "src/auth.js");
  assert.equal(graph.byId.get("auth_login").sourceLocation, "L12");
  assert.equal(graph.byId.get("auth_login").communityName, "Community 3");
  assert.equal(graph.links[0].relation, "calls");
  assert.equal(graph.links[2].confidence, "INFERRED");
  assert.equal(graph.meta.builtAtCommit, fixture.built_at_commit);
  assert.equal(graph.meta.graphVersion, "0.9.124");
});

test("aggregates multiple symbols per file and reports missing files as unknown", () => {
  const graph = normalizeGraphifyGraph(fixture);
  const result = analyzeComponentFiles(
    ["src/auth.js", "src/not-indexed.py"],
    graph,
  );
  assert.deepEqual(result.mappedFiles, ["src/auth.js"]);
  assert.deepEqual(result.unmappedFiles, ["src/not-indexed.py"]);
  assert.equal(result.symbolCount, 2);
  assert.equal(result.evidenceStatus, "partial");
});

test("computes direct dependencies and dependents without treating contains as dependency", () => {
  const graph = normalizeGraphifyGraph(fixture);
  const result = analyzeComponentFiles(["src/auth.js"], graph);
  assert.equal(result.directDependencies.length, 1);
  assert.equal(result.directDependencies[0].file, "src/routes.js");
  assert.equal(result.directDependencies[0].relations.references, 1);
  assert.equal(result.directDependents.length, 1);
  assert.equal(result.directDependents[0].file, "src/routes.js");
  assert.equal(result.directDependents[0].relations.calls, 1);
  assert.equal(result.directDependencies[0].evidence.INFERRED, 1);
  assert.equal(result.directDependents[0].evidence.EXTRACTED, 1);
});

test("reports unindexed components without claiming they have no dependencies", () => {
  const graph = normalizeGraphifyGraph(fixture);
  const result = analyzeComponentFiles(["not/in/graph.py"], graph);
  assert.equal(result.evidenceStatus, "unindexed");
  assert.deepEqual(result.mappedFiles, []);
  assert.deepEqual(result.unmappedFiles, ["not/in/graph.py"]);
  assert.equal(result.directDependencies.length, 0);
  assert.equal(result.directDependents.length, 0);
});

test("creates exact-commit GitHub source links with line anchors", () => {
  assert.equal(
    sourceUrl("https://github.com/acme/project", fixture.built_at_commit, "src/auth file.js", "L31"),
    "https://github.com/acme/project/blob/0123456789abcdef0123456789abcdef01234567/src/auth%20file.js#L31",
  );
  assert.equal(sourceUrl("https://github.com/acme/project", "", "src/auth.js", "L12"), null);
});

test("separates code files from documentation and structured source maps", () => {
  assert.equal(isCodePath("sync-worker/src/index.js"), true);
  assert.equal(isCodePath("04_SOURCE_ENGINE/reader.py"), true);
  assert.equal(isCodePath("docs/README.md"), false);
  assert.equal(isCodePath("03_KNOWLEDGE_GRAPH/nodes.json"), false);
});
