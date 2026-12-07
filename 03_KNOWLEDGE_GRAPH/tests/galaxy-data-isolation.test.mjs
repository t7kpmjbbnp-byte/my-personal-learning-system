import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const root = new URL("../", import.meta.url);
const readJson = (name) => JSON.parse(readFileSync(new URL(name, root), "utf8"));
const html = readFileSync(new URL("universe.html", root), "utf8");
const inlineScripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const runtime = inlineScripts.at(-1)?.[1] ?? "";

function topicSlug(value) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

test("runtime inline JavaScript parses", () => {
  assert.ok(runtime.length > 0, "universe.html must contain its inline application script");
  assert.doesNotThrow(() => new vm.Script(runtime));
});

test("CLS curriculum source-review metadata matches the page audit", () => {
  const curriculum = readJson("cls_tieu_hoa_curriculum.json");
  const audit = readJson("cls_tieu_hoa_source_audit.json");
  assert.equal(audit.visual_page_review.status, "complete");
  assert.equal(audit.visual_page_review.reviewed_pages, 35);
  assert.equal(audit.visual_page_review.total_pages, 35);
  assert.equal(curriculum.subject.source_verification,
    "visual_35_pages_reviewed_medical_validation_separate");
  assert.ok(curriculum.caveats.some(item => item.includes("35/35") && item.includes("không phải thẩm định y khoa")));
});

test("symptom curriculum is an independent 8-topic / 24-satellite catalog", () => {
  const symptom = readJson("trieu_chung_tieu_hoa_curriculum.json");
  const cls = readJson("cls_tieu_hoa_satellites.json");
  assert.equal(symptom.galaxy_id, "trieuchung");
  assert.equal(symptom.topics.length, 8);
  assert.equal(symptom.topics.reduce((n, topic) => n + topic.satellites.length, 0), 24);
  assert.equal(Object.keys(cls.topics).length, 17);
  for (const topic of symptom.topics) {
    assert.equal(topic.topic_id, "trieuchung.symptoms." + topicSlug(topic.name));
    assert.equal(topic.satellites.length, 3);
    for (let i = 0; i < topic.satellites.length; i++) {
      assert.equal(topic.satellites[i].id, "SRC-TRIEUCHUNG-" + topic.topic_id + "-" + (i + 1));
    }
    assert.equal(Object.hasOwn(cls.topics, topic.name), false, topic.name + " must not exist in CLS catalog");
  }
});

test("symptom source map and coverage resolve only symptom IDs", () => {
  const curriculum = readJson("trieu_chung_tieu_hoa_curriculum.json");
  const source = readJson("trieu_chung_tieu_hoa_source_map.json");
  const coverage = readJson("trieu_chung_tieu_hoa_coverage.json");
  const satelliteIds = new Set(curriculum.topics.flatMap(topic => topic.satellites.map(item => item.id)));
  assert.equal(source.notes.length, 8);
  assert.equal(source.note_link_mode, "shared_index");
  assert.equal(source.note_index_title, "Chỉ mục tri thức theo trang – Triệu chứng học tiêu hóa");
  assert.equal(new Set(source.notes.map(note => note.note_url)).size, 1,
    "the 8 logical source sections intentionally resolve to one Notion index page");
  assert.match(runtime, /note_link_mode==="shared_index"/);
  assert.match(runtime, /new Set\(refs\.map\(n=>n\.note_url\)/);
  assert.match(runtime, /function renderPlanetPanel\(id\)[\s\S]*?note_link_mode==="shared_index"/,
    "mother-planet source panel must also deduplicate shared Notion index links");
  assert.equal(coverage.summary.topic_count, 8);
  assert.equal(coverage.summary.satellite_count, 24);
  assert.equal(coverage.summary.linked_satellites, 24);
  assert.equal(coverage.summary.unlinked_satellites, 0);
  assert.equal(coverage.summary.source_link_count, 24);
  for (const note of source.notes) {
    assert.equal(note.verification_status, "in_progress");
    assert.ok(note.universe_topic_id.startsWith("trieuchung.symptoms."));
    assert.equal(note.universe_satellite_ids.length, 3);
    for (const id of note.universe_satellite_ids) assert.ok(satelliteIds.has(id), "unmapped symptom satellite " + id);
  }
  for (const topic of coverage.topics) {
    assert.ok(topic.topic_id.startsWith("trieuchung.symptoms."));
    for (const satellite of topic.satellites) {
      assert.ok(satellite.satellite_id.startsWith("SRC-TRIEUCHUNG-trieuchung.symptoms."));
      assert.equal(satellite.source_refs.length, 1);
      assert.equal(satellite.verification_status, "in_progress");
    }
  }
});

test("CLS data remains isolated and unchanged in scope", () => {
  const clsCatalog = readJson("cls_tieu_hoa_satellites.json");
  const clsSource = readJson("cls_tieu_hoa_source_map.json");
  const clsCoverage = readJson("cls_tieu_hoa_coverage.json");
  assert.equal(clsCatalog.galaxy_id, "cls");
  assert.equal(Object.keys(clsCatalog.topics).length, 17);
  assert.equal(clsSource.notes.length, 38);
  assert.equal(clsCoverage.summary.satellite_count, 57);
  assert.equal(clsCoverage.summary.linked_satellites, 57);
  assert.ok(clsSource.notes.every(note => note.note_id.startsWith("SRC-CLS-TIEUHOA-")));
  assert.ok(clsCoverage.topics.every(topic => topic.topic_id.startsWith("cls.")));
});

for (const prefix of ["cls_tieu_hoa", "trieu_chung_tieu_hoa"]) {
  test(`${prefix} coverage source references stay consistent with the canonical source map`, () => {
    const source = readJson(`${prefix}_source_map.json`);
    const coverage = readJson(`${prefix}_coverage.json`);
    const notesById = new Map(source.notes.map(note => [note.note_id, note]));
    let links = 0;
    for (const topic of coverage.topics) {
      for (const satellite of topic.satellites) {
        for (const ref of satellite.source_refs) {
          links++;
          const canonical = notesById.get(ref.note_id);
          assert.ok(canonical, "coverage references an unknown source note: " + ref.note_id);
          for (const field of ["title", "note_url", "page_locator", "evidence_type", "verification_status"]) {
            assert.equal(ref[field], canonical[field], ref.note_id + " has stale " + field + " in coverage");
          }
          assert.ok(canonical.universe_satellite_ids.includes(satellite.satellite_id),
            "coverage contains an edge absent from the source map: " + ref.note_id);
        }
      }
    }
    assert.equal(links, coverage.summary.source_link_count);
  });
}

test("runtime uses galaxy-scoped catalogs, source maps, and coverage", () => {
  assert.match(runtime, /function catalogForTopic\(topic\)/);
  assert.match(runtime, /function sourceMapForTopic\(id\)/);
  assert.match(runtime, /function coverageMapForTopic\(id\)/);
  assert.match(runtime, /function sourceNotesForSatellite\(id,index\).*sourceMapForTopic\(id\)/s);
  assert.match(runtime, /function coverageForSatellite\(id,index\).*coverageMapForTopic\(id\)/s);
  assert.match(runtime, /loadGalaxySourceData\("cls"/);
  assert.match(runtime, /loadGalaxySourceData\("trieuchung"/);
  assert.doesNotMatch(runtime, /CLS_SOURCE_SATELLITES/);
  assert.doesNotMatch(runtime, /sourceNoteMap\.notes\s*=\s*\[/);
  assert.match(runtime, /if\(Array\.isArray\(r\.lessons\)&&r\.lessons\.length\)return r;/);
});

test("topic progress IDs and source routing are galaxy-scoped", () => {
  const cls = { id: "cls", groups: [{ id: "morphology", topics: ["Siêu âm bụng"] }] };
  const symptom = { id: "trieuchung", groups: [{ id: "symptoms", topics: ["Siêu âm bụng"] }] };
  const clsId = "cls.morphology.sieu-am-bung";
  const symptomId = "trieuchung.symptoms.sieu-am-bung";
  const clsSource = readJson("cls_tieu_hoa_source_map.json");
  const symptomSource = readJson("trieu_chung_tieu_hoa_source_map.json");
  const clsCoverage = readJson("cls_tieu_hoa_coverage.json");
  const symptomCoverage = readJson("trieu_chung_tieu_hoa_coverage.json");
  const context = vm.createContext({
    state: { topics: { [clsId]: { level: 3 }, [symptomId]: { level: 1 } } },
    allTopics: () => [
      { id: clsId, g: cls },
      { id: symptomId, g: symptom }
    ],
    sourceMapsByGalaxy: { cls: clsSource, trieuchung: symptomSource },
    coverageMapsByGalaxy: { cls: clsCoverage, trieuchung: symptomCoverage }
  });
  vm.runInContext(
    runtime.slice(runtime.indexOf("function topicId(g,gr,t)"),
      runtime.indexOf("function lessonCompletedForPriority")),
    context
  );
  vm.runInContext(
    runtime.slice(runtime.indexOf("function sourceMapForTopic"),
      runtime.indexOf("function galaxyContent")),
    context
  );
  assert.equal(vm.runInContext('topicId({id:"cls"},{id:"morphology"},"Siêu âm bụng")', context), clsId);
  assert.equal(vm.runInContext('topicId({id:"trieuchung"},{id:"symptoms"},"Siêu âm bụng")', context), symptomId);
  assert.notEqual(clsId, symptomId);
  assert.equal(vm.runInContext('rec("' + clsId + '").level', context), 3);
  assert.equal(vm.runInContext('rec("' + symptomId + '").level', context), 1);
  assert.equal(vm.runInContext('sourceMapForTopic("' + clsId + '").source_id', context), clsSource.source_id);
  assert.equal(vm.runInContext('sourceMapForTopic("' + symptomId + '").source_id', context), symptomSource.source_id);
  assert.equal(vm.runInContext('coverageMapForTopic("' + clsId + '").summary.satellite_count', context), 57);
  assert.equal(vm.runInContext('coverageMapForTopic("' + symptomId + '").summary.satellite_count', context), 24);
  assert.match(runtime, /topicId:id,baseRevision:remote\?\.revision\|\|0/,
    "snapshot sync must send the full galaxy-scoped topic ID");
  assert.match(runtime, /function getCloudActivityEvents\(topicId\)[\s\S]*?\?topicId="\+encodeURIComponent\(topicId\)/,
    "Event Log reads must filter by the same galaxy-scoped topic ID");
});

test("source and coverage fetch failures are isolated symmetrically", async () => {
  const helperStart = runtime.indexOf("async function fetchGalaxyJson");
  const helperEnd = runtime.indexOf("async function loadSourceNoteMap", helperStart);
  assert.ok(helperStart >= 0 && helperEnd > helperStart, "loader helpers must be present");
  const helpers = runtime.slice(helperStart, helperEnd);
  const symptomSource = readJson("trieu_chung_tieu_hoa_source_map.json");
  const symptomCoverage = readJson("trieu_chung_tieu_hoa_coverage.json");
  const clsSource = readJson("cls_tieu_hoa_source_map.json");
  const clsCoverage = readJson("cls_tieu_hoa_coverage.json");

  async function runWithFailure(failedPrefix) {
    const context = vm.createContext({
      sourceMapsByGalaxy: { cls: null, trieuchung: null },
      coverageMapsByGalaxy: { cls: null, trieuchung: null },
      console: { warn() {} },
      fetch: async (url) => {
        const path = String(url).replace("./", "");
        if (path.startsWith(failedPrefix)) return { ok: false, status: 503 };
        const files = {
          "cls_tieu_hoa_source_map.json": clsSource,
          "cls_tieu_hoa_coverage.json": clsCoverage,
          "trieu_chung_tieu_hoa_source_map.json": symptomSource,
          "trieu_chung_tieu_hoa_coverage.json": symptomCoverage
        };
        return { ok: true, json: async () => files[path] };
      }
    });
    vm.runInContext(helpers, context);
    await vm.runInContext(`Promise.all([
      loadGalaxySourceData("cls","cls_tieu_hoa_source_map.json","cls_tieu_hoa_coverage.json","SRC-CLS-TIEUHOA-20261128",38,57),
      loadGalaxySourceData("trieuchung","trieu_chung_tieu_hoa_source_map.json","trieu_chung_tieu_hoa_coverage.json","SRC-TRIEUCHUNG-TIEUHOA-20261129",8,24)
    ])`, context);
    return context;
  }

  const clsFails = await runWithFailure("cls_tieu_hoa_");
  assert.equal(clsFails.sourceMapsByGalaxy.cls, null);
  assert.equal(clsFails.coverageMapsByGalaxy.cls, null);
  assert.equal(clsFails.sourceMapsByGalaxy.trieuchung.notes.length, 8);
  assert.equal(clsFails.coverageMapsByGalaxy.trieuchung.summary.satellite_count, 24);

  const symptomFails = await runWithFailure("trieu_chung_tieu_hoa_");
  assert.equal(symptomFails.sourceMapsByGalaxy.trieuchung, null);
  assert.equal(symptomFails.coverageMapsByGalaxy.trieuchung, null);
  assert.equal(symptomFails.sourceMapsByGalaxy.cls.notes.length, 38);
  assert.equal(symptomFails.coverageMapsByGalaxy.cls.summary.satellite_count, 57);
});


test("screen-space picking chooses the nearest visible target instead of overlapping 3D hit volumes", () => {
  const helperStart = runtime.indexOf("function nearestScreenTarget(");
  const helperEnd = runtime.indexOf("function showMotherSystem3D(", helperStart);
  assert.ok(helperStart >= 0 && helperEnd > helperStart, "screen-space picker helper must be present");
  const context = vm.createContext({});
  vm.runInContext(runtime.slice(helperStart, helperEnd), context);
  const pick = vm.runInContext("nearestScreenTarget", context);
  const first = { id: "first" };
  const second = { id: "second" };
  assert.equal(pick([
    { x: 100, y: 100, z: 0.4, target: first },
    { x: 108, y: 100, z: -0.2, target: second }
  ], 106, 100, 48), second, "closest projected center wins when target zones overlap");
  assert.equal(pick([
    { x: 100, y: 100, z: -0.2, target: first },
    { x: 100, y: 100, z: 0.4, target: second }
  ], 100, 100, 48), first, "depth breaks exact screen-distance ties in favor of the nearer target");
  assert.equal(pick([{ x: 200, y: 200, z: 0, target: first }], 100, 100, 48), null, "distant taps do not select a planet");
  assert.equal(pick([{ x: 100, y: 100, z: 1.2, target: first }], 100, 100, 48), null, "targets behind the camera are ignored");
});

test("mother planets and satellites use screen-space target selection without oversized invisible hit spheres", () => {
  assert.match(runtime, /nearestScreenTarget\(candidates,clientX,clientY,48\)/);
  assert.match(runtime, /p\.mesh\.getWorldPosition\(point\)/);
  assert.match(runtime, /s\.getWorldPosition\(point\)/);
  assert.doesNotMatch(runtime, /hitRadius=Math\.max\(\.92,size\*4\.2\)/);
  assert.doesNotMatch(runtime, /new THREE\.SphereGeometry\(radius\*2\.4,20,16\)/);
  assert.match(runtime, /\[halo,core\]=s\.children/);
  assert.doesNotMatch(runtime, /\[hit,halo,core\]=s\.children/);
  assert.match(runtime, /function fitMotherOrbitCameraDistance\(maxOrbit,aspect,fovDegrees=48\)/);
  assert.match(runtime, /distance=fitMotherOrbitCameraDistance\(3\+\(topics\.length-1\)\*\.52,host\.clientWidth\/Math\.max\(1,host\.clientHeight\)\)/);
  assert.match(runtime, /distance=Math\.max\(13,Math\.min\(84,distance\)\)/);
  assert.match(runtime, /function resize\(\).*fitMotherOrbitCameraDistance/s);
});

test("responsive mother-system camera fits the outer CLS orbit on narrow phone viewports", () => {
  const start = runtime.indexOf("function fitMotherOrbitCameraDistance(");
  const end = runtime.indexOf("function showMotherSystem3D(", start);
  assert.ok(start >= 0 && end > start, "responsive camera fit helper must exist");
  const context = vm.createContext({});
  vm.runInContext(runtime.slice(start, end), context);
  const fit = vm.runInContext("fitMotherOrbitCameraDistance", context);
  const outerOrbit = 3 + (17 - 1) * 0.52;
  for (const aspect of [390 / 844, 320 / 844, 844 / 390, 1280 / 800]) {
    const distance = fit(outerOrbit, aspect);
    const nearDepth = distance - outerOrbit * Math.cos(1.42);
    const horizontalHalfView = nearDepth * Math.tan(48 * Math.PI / 360) * aspect;
    assert.ok(outerOrbit / horizontalHalfView < 0.92, "outer orbit should retain screen margin at aspect " + aspect);
    assert.ok(distance <= 84, "camera fit must stay within the supported zoom range");
  }
});