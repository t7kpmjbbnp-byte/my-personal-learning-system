import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js";

(() => {
  const lobby = document.querySelector(".cosmic-login-lobby");
  const canvas = document.getElementById("cosmic3DScene");
  const login = document.getElementById("cosmicLoginButton");
  if (!lobby || !canvas || !login) return;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: "high-performance" });
  } catch (error) {
    lobby.dataset.sceneFallback = "true";
    const status = document.getElementById("cosmicLoginStatus");
    if (status) {
      status.textContent = "Chế độ đồ họa 3D không khả dụng trên trình duyệt này · Vẫn có thể đăng nhập";
      status.classList.add("visible");
    }
    // Keep authentication usable even when WebGL cannot initialize.
    login.disabled = false;
    login.classList.remove("ship-intro");
    return;
  }

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x02050d);
  const camera = new THREE.PerspectiveCamera(52, window.innerWidth / window.innerHeight, 0.1, 220);
  // Third-person chase composition: camera sits behind the ship and looks toward the black hole.
  camera.position.set(0, 1.8, 16.5);
  camera.lookAt(0, 0, -8);

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.22;

  const clock = new THREE.Clock();
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const uniforms = { time: { value: 0 } };

  // Deep-space star field: multiple depth layers create parallax without moving the map.
  function makeStars(count, spread, size, opacity) {
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const palette = [new THREE.Color(0xd8eaff), new THREE.Color(0xffd9b0), new THREE.Color(0x91cfff)];
    for (let i = 0; i < count; i++) {
      positions[i * 3] = (Math.random() - 0.5) * spread * 2;
      positions[i * 3 + 1] = (Math.random() - 0.5) * spread * 2;
      positions[i * 3 + 2] = -5 - Math.random() * 12;
      const c = palette[Math.floor(Math.random() * palette.length)];
      colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    const material = new THREE.PointsMaterial({ size, vertexColors: true, transparent: true, opacity, sizeAttenuation: true, depthWrite: false });
    const points = new THREE.Points(geometry, material);
    scene.add(points);
    return points;
  }
  const starLayers = [makeStars(900, 18, 0.035, 0.72), makeStars(300, 13, 0.065, 0.92)];

  function nebulaTexture(inner, outer) {
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const ctx = c.getContext("2d");
    const g = ctx.createRadialGradient(128, 128, 2, 128, 128, 126);
    g.addColorStop(0, inner); g.addColorStop(0.35, outer); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 256);
    return new THREE.CanvasTexture(c);
  }
  const nebulae = [
    { x: -4.5, y: 1.7, s: 5.8, color: ["rgba(33,105,190,.25)", "rgba(28,74,150,.10)"] },
    { x: 4.1, y: 2.4, s: 5.1, color: ["rgba(123,62,160,.20)", "rgba(91,46,145,.08)"] },
    { x: -2.7, y: -2.6, s: 4.4, color: ["rgba(30,137,165,.18)", "rgba(24,95,139,.07)"] }
  ];
  for (const n of nebulae) {
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: nebulaTexture(...n.color), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    sprite.position.set(n.x, n.y, -8);
    sprite.scale.set(n.s, n.s, 1);
    scene.add(sprite);
  }

  // Black hole: true 3D event horizon, tilted volumetric accretion torus, photon ring and polar jets.
  const blackHole = new THREE.Group();
  blackHole.position.set(0, 0.15, -8);
  scene.add(blackHole);

  const core = new THREE.Mesh(
    new THREE.SphereGeometry(1.12, 96, 64),
    new THREE.MeshPhysicalMaterial({ color: 0x000000, roughness: 0.18, metalness: 0.15, clearcoat: 0.4 })
  );
  blackHole.add(core);

  const horizonGlow = new THREE.Mesh(
    new THREE.SphereGeometry(1.18, 64, 48),
    new THREE.MeshBasicMaterial({ color: 0x080503, side: THREE.BackSide, transparent: true, opacity: 0.55 })
  );
  blackHole.add(horizonGlow);

  const disk = new THREE.Group();
  disk.rotation.set(THREE.MathUtils.degToRad(69), 0, THREE.MathUtils.degToRad(-13));
  blackHole.add(disk);

  const diskMaterial = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { uTime: uniforms.time },
    vertexShader: `varying vec2 vUv; varying vec3 vPos; void main(){vUv=uv;vPos=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `
      varying vec2 vUv; varying vec3 vPos; uniform float uTime;
      void main(){
        vec2 p=vPos.xy; float r=length(p); float a=atan(p.y,p.x);
        float ring=smoothstep(1.14,1.42,r)*(1.0-smoothstep(6.75,7.18,r));
        float bands=0.68+0.22*sin(a*17.0+uTime*0.7+r*7.0)+0.10*sin(a*39.0-uTime*1.2);
        float innerHot=exp(-pow((r-1.48)*2.0,2.0)); float outerHot=exp(-pow((r-5.9)*0.72,2.0)); float hot=max(innerHot,outerHot*0.24);
        vec3 dark=vec3(0.055,0.035,0.028);
        vec3 orange=vec3(0.72,0.24,0.075);
        vec3 gold=vec3(1.0,0.72,0.34);
        vec3 white=vec3(1.0,0.91,0.72);
        vec3 col=mix(dark,orange,smoothstep(1.2,1.65,r));
        col=mix(col,gold,hot*0.82);
        col=mix(col,white,pow(hot,5.0)*0.72);
        float Doppler=0.70+0.30*cos(a-0.5);
        float alpha=ring*bands*Doppler;
        gl_FragColor=vec4(col*bands*Doppler,alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const diskMesh = new THREE.Mesh(new THREE.RingGeometry(1.18, 7.15, 384, 12), diskMaterial);
  disk.add(diskMesh);
  const outerPlasma = new THREE.Mesh(
    new THREE.RingGeometry(5.6, 8.4, 320, 4),
    new THREE.MeshBasicMaterial({ color: 0x9b4c2a, transparent: true, opacity: 0.11, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  disk.add(outerPlasma);

  const photonRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.205, 0.028, 20, 280),
    new THREE.MeshBasicMaterial({ color: 0xffd39a, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending })
  );
  photonRing.scale.set(1, 0.46, 1);
  photonRing.rotation.copy(disk.rotation);
  blackHole.add(photonRing);
  const photonHalo = new THREE.Mesh(
    new THREE.TorusGeometry(1.32, 0.075, 24, 280),
    new THREE.MeshBasicMaterial({ color: 0xff9b43, transparent: true, opacity: 0.24, blending: THREE.AdditiveBlending })
  );
  photonHalo.scale.set(1, 0.43, 1);
  photonHalo.rotation.copy(disk.rotation);
  blackHole.add(photonHalo);

  const outerRing = new THREE.Mesh(
    new THREE.TorusGeometry(7.7, 0.13, 16, 320),
    new THREE.MeshBasicMaterial({ color: 0xff7626, transparent: true, opacity: 0.24, blending: THREE.AdditiveBlending })
  );
  outerRing.scale.set(1, 0.38, 1);
  outerRing.rotation.copy(disk.rotation);
  blackHole.add(outerRing);

  const jetMaterial = new THREE.MeshBasicMaterial({ color: 0xffc17a, transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false });
  for (const sign of [-1, 1]) {
    const jet = new THREE.Mesh(new THREE.ConeGeometry(0.34, 8.8, 48, 1, true), jetMaterial.clone());
    jet.position.set(0, sign * 5.0, -0.15);
    if (sign < 0) jet.rotation.z = Math.PI;
    jet.scale.x = 0.52;
    blackHole.add(jet);
  }

  const dustGeometry = new THREE.BufferGeometry();
  const dustCount = 520;
  const dustPositions = new Float32Array(dustCount * 3);
  const dustColors = new Float32Array(dustCount * 3);
  for (let i = 0; i < dustCount; i++) {
    const a = Math.random() * Math.PI * 2;
    const r = 1.45 + Math.random() * 6.55;
    dustPositions[i * 3] = Math.cos(a) * r;
    dustPositions[i * 3 + 1] = Math.sin(a) * r * 0.34;
    dustPositions[i * 3 + 2] = (Math.random() - 0.5) * 0.12;
    dustColors[i * 3] = 1; dustColors[i * 3 + 1] = 0.42 + Math.random() * 0.5; dustColors[i * 3 + 2] = 0.12;
  }
  dustGeometry.setAttribute("position", new THREE.BufferAttribute(dustPositions, 3));
  dustGeometry.setAttribute("color", new THREE.BufferAttribute(dustColors, 3));
  const dust = new THREE.Points(dustGeometry, new THREE.PointsMaterial({ size: 0.028, vertexColors: true, transparent: true, opacity: 0.58, blending: THREE.AdditiveBlending, depthWrite: false }));
  disk.add(dust);

  // Detailed silver-Titan ship assembled from real meshes; the clickable control is only a hit target.
  const ship = new THREE.Group();
  // Nose points into the scene (-Z); the camera sees the ship from behind.
  ship.rotation.set(-Math.PI / 2, 0, 0);
  const hullMat = new THREE.MeshStandardMaterial({ color: 0x87939a, metalness: 0.78, roughness: 0.42, emissive: 0x080d12, emissiveIntensity: 0.08 });
  const edgeMat = new THREE.MeshStandardMaterial({ color: 0xb8c0c3, metalness: 0.82, roughness: 0.34, emissive: 0x11191e, emissiveIntensity: 0.12 });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x20282d, metalness: 0.72, roughness: 0.48 });
  const glassMat = new THREE.MeshPhysicalMaterial({ color: 0x182b38, metalness: 0.36, roughness: 0.12, transmission: 0.12, transparent: true, opacity: 0.96, clearcoat: 1, clearcoatRoughness: 0.08, emissive: 0x07131c, emissiveIntensity: 0.16 });
  const blueLight = new THREE.MeshBasicMaterial({ color: 0x70ddff });
  const shipHull = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.31, 2.18, 24, 4, false), hullMat);
  shipHull.position.y = 0.05;
  ship.add(shipHull);
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.115, 0.42, 24), edgeMat);
  nose.position.y = 1.35;
  ship.add(nose);
  const dorsal = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.82, 0.28), edgeMat);
  dorsal.position.set(0, -0.25, 0.18);
  ship.add(dorsal);
  const spine = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.20, 0.95, 12), edgeMat);
  spine.position.y = -0.35;
  ship.add(spine);
  const cockpit = new THREE.Mesh(new THREE.SphereGeometry(0.19, 40, 28), glassMat);
  cockpit.scale.set(0.82, 1.2, 0.72);
  cockpit.position.set(0, 0.56, 0.19);
  ship.add(cockpit);
  const cockpitFrame = new THREE.Mesh(new THREE.TorusGeometry(0.195, 0.018, 10, 48), edgeMat);
  cockpitFrame.scale.set(0.86, 1.15, 1);
  cockpitFrame.position.set(0, 0.55, 0.19);
  ship.add(cockpitFrame);

  function addWing(side) {
    const shape = new THREE.Shape();
    shape.moveTo(0, 0.42); shape.lineTo(side * 1.42, -0.18); shape.lineTo(side * 1.25, -0.39);
    shape.lineTo(side * 0.30, -0.30); shape.lineTo(0, -0.20); shape.closePath();
    const wing = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: 0.12, bevelEnabled: true, bevelSegments: 2, steps: 1, bevelSize: 0.035, bevelThickness: 0.035 }), hullMat);
    wing.position.z = -0.02;
    ship.add(wing);
    const trim = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.62, 0.035), edgeMat);
    trim.position.set(side * 0.72, -0.23, 0.11);
    trim.rotation.z = side * -0.35;
    ship.add(trim);
    const nav = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 10), blueLight);
    nav.position.set(side * 0.98, -0.29, 0.13);
    ship.add(nav);
  }
  addWing(-1); addWing(1);
  // Exposed radiator panels and small service modules give the craft an industrial,
  // near-future spacecraft silhouette rather than a toy-like fighter profile.
  for (const side of [-1, 1]) {
    const radiator = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.045, 0.16), darkMat);
    radiator.position.set(side * 0.83, -0.05, -0.11);
    radiator.rotation.z = side * -0.14;
    ship.add(radiator);
    for (let fin = 0; fin < 5; fin++) {
      const rib = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.16, 0.18), edgeMat);
      rib.position.set(side * (0.58 + fin * 0.12), -0.05, -0.11);
      ship.add(rib);
    }
    const sensor = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.07, 0.22, 16), darkMat);
    sensor.rotation.z = Math.PI / 2;
    sensor.position.set(side * 0.42, 0.12, 0.04);
    ship.add(sensor);
  }
  // Raised wing spars and segmented armor make the silhouette read as a volumetric craft.
  for (const side of [-1, 1]) {
    const spar = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.075, 0.19), edgeMat);
    spar.position.set(side * 0.52, -0.12, 0.12);
    spar.rotation.z = side * -0.28;
    ship.add(spar);
    for (let i = 0; i < 3; i++) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.035, 0.14), darkMat);
      panel.position.set(side * (0.38 + i * 0.19), -0.18 - i * 0.055, 0.205);
      panel.rotation.z = side * -0.28;
      ship.add(panel);
    }
  }

  const enginePods = [];
  for (const x of [-0.18, 0.18]) {
    const pod = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.14, 0.34, 20), darkMat);
    pod.rotation.x = Math.PI / 2;
    pod.position.set(x, -0.66, -0.02);
    ship.add(pod);
    const nozzle = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.025, 8, 24), edgeMat);
    nozzle.position.set(x, -0.66, 0.13);
    ship.add(nozzle);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(0.095, 0.72, 24), new THREE.MeshBasicMaterial({ color: 0x55cfff, transparent: true, opacity: 0.76, blending: THREE.AdditiveBlending }));
    flame.position.set(x, -0.91, -0.02);
    flame.rotation.x = Math.PI;
    ship.add(flame);
    enginePods.push(flame);
  }
  const belly = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.32, 0.22), darkMat);
  belly.position.set(0, -0.62, 0.1);
  ship.add(belly);
  ship.scale.setScalar(0.86);
  scene.add(ship);

  // Warp aperture floats directly ahead of the ship, between the camera and the black hole.
  const warpGate = new THREE.Group();
  warpGate.position.set(0, -0.45, 2.15);
  warpGate.visible = false;
  const gateCore = new THREE.Mesh(new THREE.CircleGeometry(1.78, 96), new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { uTime: uniforms.time },
    vertexShader: `varying vec2 vUv; void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec2 vUv; uniform float uTime; void main(){vec2 p=vUv-0.5;float r=length(p);float a=atan(p.y,p.x);float edge=1.0-smoothstep(0.43,0.5,r);float swirl=0.5+0.5*sin(a*8.0+r*44.0-uTime*3.2);float rays=0.5+0.5*cos(a*19.0-uTime*2.1);vec3 c=mix(vec3(0.015,0.08,0.22),vec3(0.12,0.72,1.0),swirl*0.7+rays*0.2);float alpha=edge*(0.18+0.36*swirl);gl_FragColor=vec4(c,alpha);}`
  }));
  gateCore.position.z = -0.025;
  warpGate.add(gateCore);
  const gateRim = new THREE.Mesh(new THREE.TorusGeometry(1.92, 0.075, 20, 160), new THREE.MeshBasicMaterial({ color: 0x8beaff, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending }));
  warpGate.add(gateRim);
  const gateRimOuter = new THREE.Mesh(new THREE.TorusGeometry(2.12, 0.022, 12, 160), new THREE.MeshBasicMaterial({ color: 0x399dff, transparent: true, opacity: 0.7, blending: THREE.AdditiveBlending }));
  warpGate.add(gateRimOuter);
  const gateLight = new THREE.PointLight(0x39bfff, 0, 10);
  warpGate.add(gateLight);
  scene.add(warpGate);

  const shipLight = new THREE.PointLight(0x9ac7dd, 2.2, 5);
  ship.add(shipLight);
  shipLight.position.set(0, -0.95, 0.2);
  scene.add(new THREE.AmbientLight(0x8aa8ca, 1.3));
  const keyLight = new THREE.DirectionalLight(0xc8d2d8, 2.5);
  keyLight.position.set(-4, 6, 8);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0x7b9eae, 1.5);
  rimLight.position.set(5, 1, -5);
  scene.add(rimLight);
  const warmLight = new THREE.PointLight(0xffa66b, 3.8, 22);
  warmLight.position.set(0, 1.0, 3);
  scene.add(warmLight);

  function resize() {
    const w = window.innerWidth, h = window.innerHeight;
    const aspect = w / h;
    camera.aspect = aspect;
    camera.fov = aspect < 0.72 ? 54 : 48;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
    const narrow = aspect < 0.72;
    camera.fov = narrow ? 58 : 52;
    camera.position.set(0, narrow ? 1.3 : 1.8, 16.5);
    camera.lookAt(0, 0, -8);
    camera.updateProjectionMatrix();
    blackHole.scale.setScalar(narrow ? 1.32 : 2.0);
    blackHole.position.set(0, 0.15, -8);
    ship.scale.setScalar(narrow ? 1.0 : 1.22);
    ship.position.set(0, -1.25, 6.0);
    ship.userData.dockY = -1.25;
  }
  resize();
  window.addEventListener("resize", resize, { passive: true });

  // The ship is a real 3D mesh group. The visible circular control sits over its dock position.
  const shipMaterials = [];
  ship.traverse(node => {
    if (node.isMesh) {
      const mats = Array.isArray(node.material) ? node.material : [node.material];
      for (const material of mats) if (material && "emissiveIntensity" in material) shipMaterials.push(material);
    }
  });
  let shipAwake = false;
  let warpStartedAt = null;
  function openWarpGate() {
    if (warpStartedAt !== null) return;
    warpStartedAt = clock.getElapsedTime();
    warpGate.visible = true;
    warpGate.scale.setScalar(0.08);
    gateLight.intensity = 8;
    lobby.classList.add("warp-gate-open");
  }
  function wakeShip() {
    shipAwake = true;
    openWarpGate();
    shipMaterials.forEach(material => {
      material.emissive.set(shipAwake ? 0x38bfff : 0x173e55);
      material.emissiveIntensity = shipAwake ? 1.35 : 0.32;
    });
    shipLight.intensity = shipAwake ? 6.5 : 2.2;
    login.classList.toggle("ship-awake", shipAwake);
    login.setAttribute("aria-pressed", String(shipAwake));
  }
  login.addEventListener("pointerdown", wakeShip);
  login.addEventListener("click", wakeShip);
  login.addEventListener("pointerenter", () => {
    if (!login.disabled) {
      shipLight.intensity = Math.max(shipLight.intensity, 6);
    }
  });
  login.addEventListener("pointerleave", () => {
    if (!shipAwake) shipLight.intensity = 2.2;
  });

  function animate() {
    requestAnimationFrame(animate);
    const t = clock.getElapsedTime();
    uniforms.time.value = t;
    if (!reducedMotion) {
      disk.rotation.z = -0.22 + t * 0.055;
      photonRing.rotation.z = -0.22 + t * 0.055;
      photonHalo.rotation.z = -0.22 - t * 0.035;
      outerRing.rotation.z = -0.22 - t * 0.025;
      dust.rotation.z = t * 0.08;
      starLayers[0].rotation.y = t * 0.0015;
      starLayers[1].rotation.y = -t * 0.003;
    }
    if (!reducedMotion) {
      ship.position.y = -1.25 + Math.sin(t * 0.8) * 0.035;
      const pulse = (shipAwake ? 1.18 : 0.82) + Math.sin(t * (shipAwake ? 8 : 4.8)) * (shipAwake ? 0.22 : 0.1);
      for (const flame of enginePods) flame.scale.set(1, pulse, 1);
    }
    if (warpStartedAt !== null) {
      const p = THREE.MathUtils.clamp((t - warpStartedAt) / 1.25, 0, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      warpGate.scale.setScalar(0.08 + eased * 0.92);
      warpGate.rotation.z = t * 0.16;
      gateLight.intensity = 8 + Math.sin(t * 5) * 1.2;
      if (p >= 1) warpGate.scale.setScalar(1);
    }
    renderer.render(scene, camera);
  }
  login.disabled = false;
  login.classList.remove("ship-intro");
  login.classList.add("ship-ready");
  animate();

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) clock.stop(); else clock.start();
  });
})();
