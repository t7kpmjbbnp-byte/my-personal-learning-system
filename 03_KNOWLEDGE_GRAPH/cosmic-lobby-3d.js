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
  scene.background = new THREE.Color(0x08172b);
  const camera = new THREE.PerspectiveCamera(52, window.innerWidth / window.innerHeight, 0.1, 220);
  // God View rotated 45 degrees to the left around A1 while keeping the full approach visible.
  const cameraTarget = new THREE.Vector3(0, 0, -3.5);
  const godViewRadius = Math.hypot(14, 35.5);
  const godViewAngle = -Math.PI / 4;
  const cameraBaseX = Math.sin(godViewAngle) * godViewRadius;
  const cameraBaseZ = cameraTarget.z + Math.cos(godViewAngle) * godViewRadius;
  camera.position.set(cameraBaseX, 14, cameraBaseZ);
  camera.lookAt(cameraTarget);

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.48;

  const clock = new THREE.Clock();
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const uniforms = { time: { value: 0 } };
  let animationFrameId = 0;
  let pageVisible = !document.hidden;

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
  const starLayers = [makeStars(1250, 22, 0.042, 0.92), makeStars(420, 16, 0.075, 1.0)];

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
    new THREE.SphereGeometry(1.58, 128, 96),
    new THREE.MeshBasicMaterial({ color: 0x000000 })
  );
  blackHole.add(core);

  const horizonGlow = new THREE.Mesh(
    new THREE.SphereGeometry(1.535, 96, 64),
    new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.BackSide, transparent: true, opacity: 1.0 })
  );
  blackHole.add(horizonGlow);

  const disk = new THREE.Group();
  disk.rotation.set(THREE.MathUtils.degToRad(69), 0, THREE.MathUtils.degToRad(-13));
  blackHole.add(disk);

  // A1 scientific black hole: a clean spherical event horizon, one very thin photon ring,
  // and an inclined, turbulent plasma accretion disk with strong Doppler asymmetry.
  const diskMaterial = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { uTime: uniforms.time },
    vertexShader: `varying vec3 vPos; void main(){vPos=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `
      varying vec3 vPos; uniform float uTime;
      void main(){
        vec2 p=vPos.xy; float r=length(p); float a=atan(p.y,p.x);
        float innerEdge=smoothstep(1.58,2.02,r);
        float outerEdge=1.0-smoothstep(7.55,8.45,r);
        float radial=innerEdge*outerEdge;
        float turbulence=0.72+0.13*sin(a*13.0+r*5.0-uTime*0.7)+0.09*sin(a*29.0-r*11.0+uTime*1.15)+0.045*sin(a*57.0+r*19.0-uTime*1.8);
        float innerHeat=exp(-pow((r-1.72)*1.15,2.0));
        float midHeat=exp(-pow((r-3.25)*0.42,2.0));
        float doppler=clamp(0.48+0.58*cos(a-0.45),0.12,1.0);
        vec3 deep=vec3(0.12,0.035,0.012);
        vec3 ember=vec3(0.72,0.19,0.035);
        vec3 gold=vec3(1.0,0.57,0.19);
        vec3 white=vec3(1.0,0.88,0.66);
        vec3 col=mix(deep,ember,clamp(0.35+innerHeat*0.55+midHeat*0.2,0.0,1.0));
        col=mix(col,gold,clamp(innerHeat*0.78*doppler,0.0,1.0));
        col=mix(col,white,pow(innerHeat*doppler,3.0)*0.68);
        float filament=0.82+0.18*sin(a*41.0+r*22.0-uTime*1.7);
        float alpha=radial*turbulence*filament*(0.48+0.52*doppler);
        gl_FragColor=vec4(col*turbulence*doppler*1.38,min(1.0,alpha*1.22));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const diskMesh = new THREE.Mesh(new THREE.RingGeometry(1.62, 8.4, 512, 32), diskMaterial);
  disk.add(diskMesh);
  // A second, thinner plasma sheet adds a layered accretion silhouette instead of one flat orange ring.
  const upperDiskMaterial = diskMaterial.clone();
  upperDiskMaterial.uniforms = { uTime: uniforms.time };
  upperDiskMaterial.side = THREE.DoubleSide;
  upperDiskMaterial.opacity = 0.58;
  const upperDisk = new THREE.Mesh(new THREE.RingGeometry(2.0, 7.7, 512, 20), upperDiskMaterial);
  upperDisk.position.z = 0.085;
  upperDisk.rotation.z = 0.035;
  disk.add(upperDisk);
  const outerCorona = new THREE.Mesh(
    new THREE.TorusGeometry(5.2, 0.19, 18, 256),
    new THREE.MeshBasicMaterial({ color: 0x5d8dff, transparent: true, opacity: 0.13, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  outerCorona.scale.set(1, 0.34, 1);
  outerCorona.rotation.copy(disk.rotation);
  blackHole.add(outerCorona);

  // The far side of the disk is bent upward into a gravitational-lensing arc;
  // it is a plasma continuation, not an ornamental complete ring.
  const lensingCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-3.9, 0.25, -0.22),
    new THREE.Vector3(-3.0, 1.35, -0.3),
    new THREE.Vector3(-1.7, 2.35, -0.36),
    new THREE.Vector3(0.0, 2.75, -0.4),
    new THREE.Vector3(1.8, 2.3, -0.36),
    new THREE.Vector3(3.1, 1.25, -0.3),
    new THREE.Vector3(3.9, 0.18, -0.22)
  ]);
  const lensingArc = new THREE.Mesh(
    new THREE.TubeGeometry(lensingCurve, 180, 0.065, 12, false),
    new THREE.MeshBasicMaterial({ color: 0xffc17c, transparent: true, opacity: 0.52, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  lensingArc.position.z = -0.42;
  blackHole.add(lensingArc);
  const lensingArcLower = lensingArc.clone();
  lensingArcLower.scale.y = -1;
  lensingArcLower.material = lensingArc.material.clone();
  lensingArcLower.material.opacity = 0.22;
  lensingArcLower.material.side = THREE.DoubleSide;
  blackHole.add(lensingArcLower);

  const photonRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.585, 0.027, 16, 512),
    new THREE.MeshBasicMaterial({ color: 0xfff0d8, transparent: true, opacity: 0.98, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  photonRing.scale.set(1, 0.48, 1);
  photonRing.rotation.copy(disk.rotation);
  blackHole.add(photonRing);
  const photonGlow = new THREE.Mesh(
    new THREE.TorusGeometry(1.60, 0.105, 20, 512),
    new THREE.MeshBasicMaterial({ color: 0xffa95c, transparent: true, opacity: 0.32, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  photonGlow.scale.set(1, 0.48, 1);
  photonGlow.rotation.copy(disk.rotation);
  blackHole.add(photonGlow);
  // A faint secondary photon orbit makes the lensed shadow boundary read as a real optical phenomenon.
  const secondaryPhotonRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.82, 0.012, 10, 512),
    new THREE.MeshBasicMaterial({ color: 0xffd8a8, transparent: true, opacity: 0.38, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  secondaryPhotonRing.scale.set(1, 0.48, 1);
  secondaryPhotonRing.rotation.copy(disk.rotation);
  blackHole.add(secondaryPhotonRing);

  const innerPhotonRim = new THREE.Mesh(
    new THREE.TorusGeometry(1.66, 0.055, 16, 512),
    new THREE.MeshBasicMaterial({ color: 0xfff2dc, transparent: true, opacity: 0.82, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  innerPhotonRim.scale.set(1, 0.48, 1);
  innerPhotonRim.rotation.copy(disk.rotation);
  blackHole.add(innerPhotonRim);
  const holeGlowLight = new THREE.PointLight(0xff8c42, 8.5, 24);
  holeGlowLight.position.set(0, 0.25, -7.2);
  scene.add(holeGlowLight);

  const jetMaterial = new THREE.MeshBasicMaterial({ color: 0xffc17a, transparent: true, opacity: 0.10, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false });
  for (const sign of [-1, 1]) {
    const jet = new THREE.Mesh(new THREE.ConeGeometry(0.2, 3.6, 48, 1, true), jetMaterial.clone());
    jet.position.set(0, sign * 2.8, -0.15);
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
    const r = 1.78 + Math.random() * 7.35;
    dustPositions[i * 3] = Math.cos(a) * r;
    dustPositions[i * 3 + 1] = Math.sin(a) * r * 0.34;
    dustPositions[i * 3 + 2] = (Math.random() - 0.5) * 0.12;
    dustColors[i * 3] = 1; dustColors[i * 3 + 1] = 0.42 + Math.random() * 0.5; dustColors[i * 3 + 2] = 0.12;
  }
  dustGeometry.setAttribute("position", new THREE.BufferAttribute(dustPositions, 3));
  dustGeometry.setAttribute("color", new THREE.BufferAttribute(dustColors, 3));
  const dust = new THREE.Points(dustGeometry, new THREE.PointsMaterial({ size: 0.028, vertexColors: true, transparent: true, opacity: 0.58, blending: THREE.AdditiveBlending, depthWrite: false }));
  disk.add(dust);

  // B2 interstellar vessel: central command spine, panoramic forward cockpit,
  // titanium habitation ring, blue core reactor and twin aft stabilizer booms.
  // This is a deep-space exploration craft, deliberately not an aircraft/fighter.
  const ship = new THREE.Group();
  ship.rotation.set(-Math.PI / 2, 0, 0);
  const hullMat = new THREE.MeshStandardMaterial({ color: 0xb9cbd5, metalness: 0.78, roughness: 0.23, emissive: 0x183d55, emissiveIntensity: 0.34 });
  const brightTitan = new THREE.MeshStandardMaterial({ color: 0xe2edf2, metalness: 0.84, roughness: 0.19, emissive: 0x24465c, emissiveIntensity: 0.22 });
  const shadowTitan = new THREE.MeshStandardMaterial({ color: 0x435766, metalness: 0.76, roughness: 0.3, emissive: 0x102c43, emissiveIntensity: 0.18 });
  const ceramic = new THREE.MeshStandardMaterial({ color: 0x18252d, metalness: 0.64, roughness: 0.34 });
  const glassMat = new THREE.MeshPhysicalMaterial({ color: 0x244b60, metalness: 0.28, roughness: 0.08, transmission: 0.24, transparent: true, opacity: 0.88, clearcoat: 1, clearcoatRoughness: 0.04, emissive: 0x0b2937, emissiveIntensity: 0.32 });
  const cyanMat = new THREE.MeshBasicMaterial({ color: 0x83edff });
  const goldEnergyMat = new THREE.MeshBasicMaterial({ color: 0xffd58a });
  const blueCoreMat = new THREE.MeshStandardMaterial({ color: 0x1b8cb9, metalness: 0.42, roughness: 0.2, emissive: 0x087fcb, emissiveIntensity: 2.1 });
  const shipHull = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.58, 3.05, 48, 6), hullMat);
  shipHull.position.y = 0.02;
  ship.add(shipHull);

  // Broad forward command module and panoramic observation canopy.
  const bow = new THREE.Mesh(new THREE.ConeGeometry(0.49, 1.02, 8, 2), brightTitan);
  bow.scale.set(0.96, 1.04, 0.94);
  bow.position.y = 1.22;
  ship.add(bow);
  const prowSpine = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.08, 0.18), brightTitan);
  prowSpine.position.set(0, 1.16, 0.34);
  ship.add(prowSpine);
  const prowSensor = new THREE.Mesh(new THREE.SphereGeometry(0.12, 24, 16), cyanMat);
  prowSensor.position.set(0, 1.82, 0.05);
  ship.add(prowSensor);
  for (const side of [-1, 1]) {
    const forwardArmor = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.82, 0.5), shadowTitan);
    forwardArmor.position.set(side * 0.43, 0.82, 0.08);
    forwardArmor.rotation.z = side * -0.28;
    ship.add(forwardArmor);
    const armorRidge = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.7, 0.52), brightTitan);
    armorRidge.position.set(side * 0.55, 0.82, 0.19);
    armorRidge.rotation.z = side * -0.28;
    ship.add(armorRidge);
  }
  const canopy = new THREE.Mesh(new THREE.SphereGeometry(0.34, 48, 32), glassMat);
  canopy.scale.set(1.02, 0.72, 0.88);
  canopy.position.set(0, 1.45, 0.035);
  ship.add(canopy);
  const canopyRim = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.045, 12, 64), brightTitan);
  canopyRim.scale.set(1.05, 0.78, 1);
  canopyRim.position.set(0, 1.43, 0.03);
  ship.add(canopyRim);

  // Paired armored engineering modules broaden the spacecraft silhouette without aircraft wings.
  for (const side of [-1, 1]) {
    const module = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.62, 0.48), shadowTitan);
    module.position.set(side * 0.48, 0.06, 0);
    ship.add(module);
    const armorCap = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.08, 0.42), brightTitan);
    armorCap.position.set(side * 0.48, 0.38, 0);
    ship.add(armorCap);
    const serviceLight = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.28, 0.025), cyanMat);
    serviceLight.position.set(side * 0.48, 0.06, 0.245);
    ship.add(serviceLight);
  }

  // Exposed blue plasma reactor at the heart of the vessel.
  const reactor = new THREE.Mesh(new THREE.SphereGeometry(0.29, 40, 32), blueCoreMat);
  reactor.position.set(0, -0.28, 0.02);
  ship.add(reactor);
  const reactorCage = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.045, 12, 72), cyanMat);
  reactorCage.position.copy(reactor.position);
  ship.add(reactorCage);
  const reactorLight = new THREE.PointLight(0x52dfff, 4.2, 5.5);
  reactorLight.position.copy(reactor.position);
  ship.add(reactorLight);

  // Two long aft stabilizer booms trail behind the habitation ring; no swept airplane wings.
  for (const side of [-1, 1]) {
    const boom = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.65, 0.14), brightTitan);
    boom.position.set(side * 0.86, -0.72, 0);
    boom.rotation.z = side * -0.08;
    ship.add(boom);
    const stabilizer = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.66, 0.075), hullMat);
    stabilizer.position.set(side * 0.92, -1.48, 0);
    stabilizer.rotation.z = side * -0.12;
    ship.add(stabilizer);
    const cyanStrip = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.48, 0.018), cyanMat);
    cyanStrip.position.set(side * 0.92, -1.47, 0.045);
    ship.add(cyanStrip);
  }

  // Three aft-facing propulsion bells and a large central exhaust aperture.
  const enginePods = [];
  // Twin swept delta wings and armored outboard nacelles give the explorer a stronger, cinematic silhouette.
  const wingMat = new THREE.MeshStandardMaterial({ color: 0x526b7b, metalness: 0.88, roughness: 0.24, emissive: 0x0b2d43, emissiveIntensity: 0.28, side: THREE.DoubleSide });
  const wingEdgeMat = new THREE.MeshBasicMaterial({ color: 0x65dcff });
  for (const side of [-1, 1]) {
    const wingShape = new THREE.Shape();
    wingShape.moveTo(0, 0.88);
    wingShape.lineTo(1.72, 0.06);
    wingShape.lineTo(1.42, -1.18);
    wingShape.lineTo(0.52, -0.82);
    wingShape.lineTo(0.34, 0.14);
    wingShape.closePath();
    const wing = new THREE.Mesh(new THREE.ShapeGeometry(wingShape), wingMat);
    wing.scale.x = side;
    wing.position.set(side * 0.48, -0.02, -0.18);
    ship.add(wing);
    const wingRail = new THREE.Mesh(new THREE.BoxGeometry(1.24, 0.035, 0.035), wingEdgeMat);
    wingRail.position.set(side * 1.14, -0.22, -0.12);
    wingRail.rotation.z = side * -0.28;
    ship.add(wingRail);
    const nacelle = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.27, 0.78, 36), shadowTitan);
    nacelle.position.set(side * 1.34, -1.02, 0.02);
    ship.add(nacelle);
    const nacelleRim = new THREE.Mesh(new THREE.TorusGeometry(0.205, 0.045, 12, 40), brightTitan);
    nacelleRim.rotation.x = Math.PI / 2;
    nacelleRim.position.set(side * 1.34, -1.42, 0.02);
    ship.add(nacelleRim);
    const nacelleFlame = new THREE.Mesh(new THREE.ConeGeometry(0.17, 0.98, 28), new THREE.MeshBasicMaterial({ color: 0x51cfff, transparent: true, opacity: 0.82, blending: THREE.AdditiveBlending, depthWrite: false }));
    nacelleFlame.position.set(side * 1.34, -1.94, 0.02);
    nacelleFlame.rotation.x = Math.PI;
    ship.add(nacelleFlame);
    enginePods.push(nacelleFlame);
  }
  const dorsalBlade = new THREE.Mesh(new THREE.ConeGeometry(0.28, 1.08, 4), brightTitan);
  dorsalBlade.position.set(0, 0.72, -0.38);
  dorsalBlade.rotation.x = Math.PI / 2;
  ship.add(dorsalBlade);


  for (const x of [-0.27, 0, 0.27]) {
    const pod = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.2, 0.48, 28), shadowTitan);
    pod.position.set(x, -1.22, -0.02);
    ship.add(pod);
    const nozzle = new THREE.Mesh(new THREE.TorusGeometry(0.145, 0.035, 12, 32), brightTitan);
    nozzle.rotation.x = Math.PI / 2;
    nozzle.position.set(x, -1.47, -0.02);
    ship.add(nozzle);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(0.13, 0.78, 28), new THREE.MeshBasicMaterial({ color: 0x48cfff, transparent: true, opacity: 0.58, blending: THREE.AdditiveBlending }));
    flame.position.set(x, -1.78, -0.02);
    flame.rotation.x = Math.PI;
    ship.add(flame);
    const innerFlame = new THREE.Mesh(new THREE.ConeGeometry(0.075, 0.92, 24), new THREE.MeshBasicMaterial({ color: 0xe8fbff, transparent: true, opacity: 0.76, blending: THREE.AdditiveBlending, depthWrite: false }));
    innerFlame.position.set(x, -1.86, -0.015);
    innerFlame.rotation.x = Math.PI;
    ship.add(innerFlame);
    const engineLight = new THREE.PointLight(0x50cfff, 2.2, 3.2);
    engineLight.position.set(x, -1.75, 0);
    ship.add(engineLight);
    enginePods.push(flame, innerFlame);
  }
  const aftShield = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.42, 0.16, 40), ceramic);
  aftShield.position.y = -1.15;
  ship.add(aftShield);
  const hullBands = [-0.72, 0.48, 0.88];
  for (const y of hullBands) {
    const band = new THREE.Mesh(new THREE.TorusGeometry(y === -0.72 ? 0.39 : 0.34, 0.026, 10, 64), brightTitan);
    band.rotation.x = Math.PI / 2;
    band.position.y = y;
    ship.add(band);
  }
  // Layered faceted armor gives the vessel a heavier, purpose-built deep-space silhouette.
  const armorPlateMat = new THREE.MeshStandardMaterial({ color: 0x65747d, metalness: 0.9, roughness: 0.28 });
  const darkInsetMat = new THREE.MeshStandardMaterial({ color: 0x111e28, metalness: 0.72, roughness: 0.32 });
  for (const side of [-1, 1]) {
    const shoulder = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.72, 0.72), armorPlateMat);
    shoulder.position.set(side * 0.53, 0.24, 0.015);
    shoulder.rotation.z = side * -0.12;
    ship.add(shoulder);
    const inset = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.035, 0.48), darkInsetMat);
    inset.position.set(side * 0.53, 0.61, 0.02);
    ship.add(inset);
    const radiator = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.82, 0.38), shadowTitan);
    radiator.position.set(side * 0.99, -0.12, -0.02);
    radiator.rotation.z = side * -0.08;
    ship.add(radiator);
    for (let fin = 0; fin < 4; fin++) {
      const rib = new THREE.Mesh(new THREE.BoxGeometry(0.065, 0.035, 0.34), brightTitan);
      rib.position.set(side * 0.99, -0.43 + fin * 0.19, 0.0);
      ship.add(rib);
    }
  }
  const dorsalSpine = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.72, 0.22), brightTitan);
  dorsalSpine.position.set(0, 0.12, -0.31);
  ship.add(dorsalSpine);
  const keel = new THREE.Mesh(new THREE.BoxGeometry(0.3, 1.55, 0.24), shadowTitan);
  keel.position.set(0, -0.1, 0.29);
  ship.add(keel);
  const noseSensor = new THREE.Mesh(new THREE.SphereGeometry(0.105, 24, 16), cyanMat);
  noseSensor.position.set(0, 1.72, 0.02);
  ship.add(noseSensor);
  // A large rotating habitation torus and radial trusses establish the scale of a deep-space ark.
  const habitatRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.18, 0.105, 20, 128),
    brightTitan
  );
  habitatRing.rotation.x = Math.PI / 2;
  habitatRing.position.set(0, -0.22, 0);
  ship.add(habitatRing);
  const habitatInnerRail = new THREE.Mesh(
    new THREE.TorusGeometry(0.91, 0.035, 12, 128),
    cyanMat
  );
  habitatInnerRail.rotation.x = Math.PI / 2;
  habitatInnerRail.position.copy(habitatRing.position);
  ship.add(habitatInnerRail);
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const spoke = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.055, 0.25), shadowTitan);
    spoke.position.set(Math.cos(a) * 1.045, -0.22, Math.sin(a) * 1.045);
    spoke.rotation.y = -a;
    ship.add(spoke);
  }
  const dorsalArray = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.09, 1.18), shadowTitan);
  dorsalArray.position.set(0, -0.55, -0.48);
  ship.add(dorsalArray);
  const arrayGlow = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.025, 1.02), cyanMat);
  arrayGlow.position.set(0, -0.49, -0.48);
  ship.add(arrayGlow);
  ship.scale.set(1.18, 1.12, 1.18);
  scene.add(ship);

  // Warp is a torn seam in spacetime: an asymmetric rift with a dark depth,
  // turbulent plasma inside, a fractured luminous edge and branching stress cracks.
  const warpGate = new THREE.Group();
  warpGate.position.set(0, -0.45, 2.15);
  warpGate.visible = false;
  const riftShape = new THREE.Shape();
  riftShape.moveTo(-0.12, 1.92);
  riftShape.lineTo(0.28, 1.42);
  riftShape.lineTo(0.16, 0.94);
  riftShape.lineTo(0.52, 0.38);
  riftShape.lineTo(0.31, -0.18);
  riftShape.lineTo(0.48, -0.76);
  riftShape.lineTo(0.08, -1.88);
  riftShape.lineTo(-0.22, -1.34);
  riftShape.lineTo(-0.08, -0.82);
  riftShape.lineTo(-0.48, -0.26);
  riftShape.lineTo(-0.29, 0.28);
  riftShape.lineTo(-0.54, 0.96);
  riftShape.lineTo(-0.12, 1.92);
  // Give the torn aperture a beveled, extruded throat instead of a flat glowing decal.
  const riftGeometry = new THREE.ExtrudeGeometry(riftShape, {
    depth: 0.46, bevelEnabled: true, bevelSegments: 6,
    steps: 2, bevelSize: 0.095, bevelThickness: 0.12, curveSegments: 64
  });
  riftGeometry.scale(3.6, 1.5, 1);
  const riftCore = new THREE.Mesh(riftGeometry, new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { uTime: uniforms.time },
    vertexShader: `varying vec2 vUv; varying vec3 vPos; void main(){vUv=uv;vPos=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec2 vUv; varying vec3 vPos; uniform float uTime; void main(){float turbulence=0.5+0.5*sin(vPos.y*17.0-vPos.x*9.0-uTime*4.0)*sin(vPos.x*23.0+uTime*2.7);float veins=pow(0.5+0.5*sin(vPos.y*39.0+vPos.x*21.0-uTime*6.0),5.0);vec3 deep=vec3(0.002,0.008,0.025);vec3 blue=vec3(0.025,0.28,0.62);vec3 ice=vec3(0.28,0.82,1.0);vec3 c=mix(deep,blue,turbulence*0.8);c=mix(c,ice,veins*0.72);float alpha=0.48+0.22*turbulence+0.18*veins;gl_FragColor=vec4(c,alpha);}`
  }));
  riftCore.position.z = -0.24;
  warpGate.add(riftCore);

  // Nested dark throat and offset plasma sheets create visible depth and parallax in the rift.
  const throat = new THREE.Mesh(
    new THREE.CircleGeometry(1, 96),
    new THREE.MeshBasicMaterial({ color: 0x010714, transparent: true, opacity: 0.94, side: THREE.DoubleSide, depthWrite: false })
  );
  throat.scale.set(1.05, 2.25, 1);
  throat.position.set(0.04, 0.02, -0.31);
  warpGate.add(throat);
  const innerPlasma = new THREE.Mesh(
    new THREE.TorusGeometry(1.0, 0.075, 16, 160),
    new THREE.MeshBasicMaterial({ color: 0x58dfff, transparent: true, opacity: 0.56, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  innerPlasma.scale.set(0.72, 2.08, 1);
  innerPlasma.position.z = 0.02;
  warpGate.add(innerPlasma);
  const riftFilaments = new THREE.Group();
  for (let i = 0; i < 7; i++) {
    const side = i % 2 ? 1 : -1;
    const y = -1.45 + i * 0.47;
    const points = [
      new THREE.Vector3(side * 0.42, y, 0.12),
      new THREE.Vector3(side * 0.72, y + 0.18 * side, 0.2),
      new THREE.Vector3(side * (1.0 + (i % 3) * 0.18), y + 0.42 * side, 0.05),
      new THREE.Vector3(side * (1.38 + (i % 2) * 0.22), y + 0.63 * side, -0.08)
    ];
    const filament = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 48, 0.012 + (i % 3) * 0.006, 8, false),
      new THREE.MeshBasicMaterial({ color: i % 2 ? 0x9beaff : 0x4b8dff, transparent: true, opacity: 0.72, blending: THREE.AdditiveBlending, depthWrite: false })
    );
    riftFilaments.add(filament);
  }
  warpGate.add(riftFilaments);
  const riftPoints = riftShape.getPoints(180).map(p => new THREE.Vector3(p.x * 3.6, p.y * 1.5, 0.055));
  const riftCurve = new THREE.CatmullRomCurve3(riftPoints, true, "centripetal");
  const riftEdge = new THREE.Mesh(new THREE.TubeGeometry(riftCurve, 260, 0.052, 12, true),
    new THREE.MeshBasicMaterial({ color: 0x9beaff, transparent: true, opacity: 0.98, blending: THREE.AdditiveBlending, depthWrite: false }));
  warpGate.add(riftEdge);
  const riftHalo = new THREE.Mesh(new THREE.TubeGeometry(riftCurve, 260, 0.13, 10, true),
    new THREE.MeshBasicMaterial({ color: 0x247dff, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false }));
  warpGate.add(riftHalo);
  const crackPositions = [];
  for (let i = 0; i < 9; i++) {
    const side = i % 2 ? 1 : -1;
    const y = -1.45 + i * 0.34;
    const x = side * (0.38 + (i % 3) * 0.045);
    crackPositions.push(x * 3.6, y * 1.5, 0.065, (x + side * (0.28 + (i % 2) * 0.12)) * 3.6, (y + (i % 2 ? 0.22 : -0.2)) * 1.5, 0.065);
    crackPositions.push(x + side * (0.28 + (i % 2) * 0.12), y + (i % 2 ? 0.22 : -0.2), 0.065,
      x + side * (0.46 + (i % 3) * 0.08), y + (i % 2 ? 0.4 : -0.38), 0.065);
  }
  const crackGeometry = new THREE.BufferGeometry();
  crackGeometry.setAttribute("position", new THREE.Float32BufferAttribute(crackPositions, 3));
  warpGate.add(new THREE.LineSegments(crackGeometry, new THREE.LineBasicMaterial({ color: 0x72cfff, transparent: true, opacity: 0.76, blending: THREE.AdditiveBlending })));
  const gateLight = new THREE.PointLight(0x39bfff, 0, 18);
  warpGate.add(gateLight);
  const gateRimPulse = new THREE.Mesh(
    new THREE.TorusGeometry(1.05, 0.24, 18, 180),
    new THREE.MeshBasicMaterial({ color: 0x65dfff, transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  gateRimPulse.scale.set(0.78, 2.08, 1);
  gateRimPulse.position.z = 0.12;
  warpGate.add(gateRimPulse);
  scene.add(warpGate);

  const shipLight = new THREE.PointLight(0x9feaff, 3.2, 7);
  ship.add(shipLight);
  shipLight.position.set(0, -0.95, 0.2);
  scene.add(new THREE.AmbientLight(0xa8c9ed, 1.85));
  const keyLight = new THREE.DirectionalLight(0xe3f1ff, 3.1);
  keyLight.position.set(-4, 6, 8);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0x9edbff, 2.0);
  rimLight.position.set(5, 1, -5);
  scene.add(rimLight);
  const coolShipRim = new THREE.PointLight(0x48bfff, 3.8, 16);
  coolShipRim.position.set(0, -0.2, 4.6);
  scene.add(coolShipRim);
  const warmLight = new THREE.PointLight(0xffb77d, 4.1, 26);
  warmLight.position.set(0, 1.0, 3);
  scene.add(warmLight);

  // A real 3D intro: the ship is pulled into the event horizon, reappears through Warp,
  // then settles at its dock and waits for direct interaction with its visible hull.
  let introActive = !reducedMotion;
  const introStartedAt = clock.getElapsedTime();
  // Wider approach: the ship begins farther from A1 so the gravitational pull reads clearly.
  const introStartPosition = new THREE.Vector3(-3.0, -1.35, 10.2);
  const introHolePosition = new THREE.Vector3(0, 0.15, -6.65);
  const gateExitPosition = new THREE.Vector3(0, -0.45, 2.15);
  const dockPosition = new THREE.Vector3(0, -1.25, 6.0);
  let launchStartedAt = null;

  // Cinematic departure: a layered blue-white shockwave and forward warp streaks
  // amplify the ship's acceleration without adding a post-processing dependency.
  const departureFx = new THREE.Group();
  departureFx.visible = false;
  scene.add(departureFx);
  const departureRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.15, 0.075, 18, 128),
    new THREE.MeshBasicMaterial({ color: 0xb8f5ff, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  departureRing.scale.set(1, 0.72, 1);
  departureFx.add(departureRing);
  const departureHalo = new THREE.Mesh(
    new THREE.TorusGeometry(1.55, 0.19, 14, 128),
    new THREE.MeshBasicMaterial({ color: 0x258cff, transparent: true, opacity: 0.52, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  departureHalo.scale.set(1, 0.72, 1);
  departureFx.add(departureHalo);
  const departureLight = new THREE.PointLight(0x78eaff, 0, 28);
  departureFx.add(departureLight);
  const streakPositions = new Float32Array(96 * 6);
  const streakGeometry = new THREE.BufferGeometry();
  streakGeometry.setAttribute("position", new THREE.BufferAttribute(streakPositions, 3));
  const streaks = new THREE.LineSegments(streakGeometry, new THREE.LineBasicMaterial({
    color: 0xbceeff, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  departureFx.add(streaks);
  for (let i = 0; i < 96; i++) {
    const angle = Math.random() * Math.PI * 2;
    const radius = 1.1 + Math.random() * 4.2;
    const x = Math.cos(angle) * radius;
    const y = Math.sin(angle) * radius;
    const z = (Math.random() - 0.5) * 3;
    streakPositions.set([x, y, z, x * 1.9, y * 1.9, z + 1.2 + Math.random() * 2.4], i * 6);
  }
  streakGeometry.attributes.position.needsUpdate = true;

  function resize() {
    const w = window.innerWidth, h = window.innerHeight;
    const aspect = w / h;
    camera.aspect = aspect;
    camera.fov = aspect < 0.72 ? 62 : 56;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
    const narrow = aspect < 0.72;
    camera.fov = narrow ? 66 : 56;
    // High, pulled-back third-person view: the whole black hole and the complete ship trajectory remain visible.
    camera.position.set(cameraBaseX * (narrow ? 1.08 : 1), narrow ? 18 : 14, cameraTarget.z + (cameraBaseZ - cameraTarget.z) * (narrow ? 1.08 : 1));
    camera.lookAt(cameraTarget);
    camera.updateProjectionMatrix();
    blackHole.scale.setScalar(narrow ? 1.82 : 2.02);
    blackHole.position.set(0, 0.15, -8);
    ship.userData.dockScale = narrow ? 1.88 : 2.28;
    ship.position.copy(introActive ? introStartPosition : dockPosition);
    ship.scale.setScalar(ship.userData.dockScale * (introActive ? 0.84 : 1));
    ship.userData.dockY = -1.25;
    if (reducedMotion) renderer.render(scene, camera);
  }
  resize();
  window.addEventListener("resize", resize, { passive: true });

  // The ship is a real 3D mesh group. Its transparent hit target overlays the craft itself.
  let shipAwake = false;
  let warpStartedAt = null;
  function openWarpGate() {
    if (warpStartedAt !== null) return;
    warpStartedAt = clock.getElapsedTime();
    warpGate.visible = true;
    warpGate.scale.setScalar(reducedMotion ? 1 : 0.08);
    gateLight.intensity = reducedMotion ? 12 : 8;
    lobby.classList.add("warp-gate-open");
  }
  function wakeShip() {
    if (shipAwake) return;
    shipAwake = true;
    openWarpGate();
    // Keep titanium opaque and metallic; brighten only the contained plasma reactor.
    blueCoreMat.emissive.set(0x0b9fff);
    blueCoreMat.emissiveIntensity = 3.8;
    reactorLight.intensity = 7.2;
    shipLight.intensity = 6.4;
    hullMat.emissiveIntensity = 0.72;
    brightTitan.emissiveIntensity = 0.48;
    enginePods.forEach((flame, i) => { flame.material.opacity = i % 2 ? 0.96 : 0.9; });
    login.classList.add("ship-awake");
    login.setAttribute("aria-pressed", "true");
    if (reducedMotion) renderer.render(scene, camera);
  }
  login.addEventListener("click", wakeShip);
  login.addEventListener("keydown", event => {
    if ((event.key === "Enter" || event.key === " ") && !login.disabled) wakeShip();
  });

  // Hit-test the rendered 3D meshes: no visible button or decorative circle is clickable.
  const shipRaycaster = new THREE.Raycaster();
  const shipPointer = new THREE.Vector2();
  canvas.addEventListener("pointerdown", event => {
    if (login.disabled || introActive) return;
    const rect = canvas.getBoundingClientRect();
    shipPointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    shipPointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    shipRaycaster.setFromCamera(shipPointer, camera);
    if (shipRaycaster.intersectObject(ship, true).length) login.click();
  });
  window.addEventListener("cosmic:launch", () => {
    if (reducedMotion) {
      ship.visible = false;
      departureFx.visible = false;
      renderer.render(scene, camera);
      return;
    }
    if (launchStartedAt === null) {
      launchStartedAt = clock.getElapsedTime();
      departureFx.visible = true;
      departureFx.position.copy(dockPosition);
      departureRing.scale.set(0.18, 0.18, 0.18);
      departureHalo.scale.set(0.12, 0.12, 0.12);
      departureLight.intensity = 18;
      streaks.material.opacity = 0.95;
    }
  });

  function scheduleAnimationFrame() {
    if (reducedMotion || !pageVisible || animationFrameId) return;
    animationFrameId = requestAnimationFrame(animate);
  }

  function animate() {
    animationFrameId = 0;
    if (!pageVisible) return;
    const t = clock.getElapsedTime();
    uniforms.time.value = t;

    if (introActive) {
      const introTime = t - introStartedAt;
      // 0–3.8s: visible struggle against the pull. 3.8–4.7s: the ship finally
      // loses the fight and is swallowed. 4.9s onward: a nose-first Warp escape.
      const struggleEnd = 3.8;
      const swallowedEnd = 4.55;
      const warpStart = 5.15;
      const emergeEnd = 6.95;
      const introEnd = 8.4;

      if (introTime < struggleEnd) {
        const p = THREE.MathUtils.clamp(introTime / struggleEnd, 0, 1);
        // Strong, accelerating gravitational capture: the path tightens into a fast spiral instead of gentle bobbing.
        const eased = Math.pow(p, 1.72);
        const pull = new THREE.Vector3().lerpVectors(introStartPosition, introHolePosition, eased * 0.88);
        const spiralAngle = introTime * (5.5 + p * 8.5);
        const spiralEnvelope = Math.sin(Math.PI * p);
        const spiralX = Math.cos(spiralAngle) * 1.65 * spiralEnvelope;
        const spiralY = Math.sin(spiralAngle) * 0.95 * spiralEnvelope;
        const resistance = Math.sin(introTime * 17) * (0.08 + p * 0.08);
        ship.visible = true;
        ship.position.set(pull.x + spiralX, pull.y + spiralY + resistance, pull.z);
        ship.scale.setScalar(ship.userData.dockScale * THREE.MathUtils.lerp(0.96, 0.52, eased));
        // Tail-first orientation is maintained while the hull is violently torqued around the tightening infall spiral.
        ship.rotation.set(Math.PI / 2 + Math.sin(spiralAngle * 1.4) * 0.13,
          Math.cos(spiralAngle) * 0.28, Math.sin(spiralAngle * 1.15) * (0.12 + p * 0.2));
        enginePods.forEach((flame, i) => { flame.material.opacity = 1; flame.scale.set(1, 1.65 + Math.sin(introTime * 24 + i) * 0.32, 1); });
        // Subtle camera recoil communicates the tidal force without losing the wide God View.
        camera.position.x = cameraBaseX + Math.sin(introTime * 19) * (0.025 + p * 0.055);
        camera.position.y = (window.innerWidth / window.innerHeight < 0.72 ? 18 : 14) + Math.cos(introTime * 16) * (0.018 + p * 0.04);
      } else if (introTime < swallowedEnd) {
        const p = THREE.MathUtils.clamp((introTime - struggleEnd) / (swallowedEnd - struggleEnd), 0, 1);
        const eased = Math.pow(p, 1.35);
        ship.visible = true;
        ship.position.lerpVectors(introHolePosition.clone().add(new THREE.Vector3(0.18, -0.12, 1.55)), introHolePosition, eased);
        ship.scale.setScalar(ship.userData.dockScale * THREE.MathUtils.lerp(0.52, 0.006, eased));
        ship.rotation.set(Math.PI / 2 + p * 0.18, Math.sin(p * Math.PI * 2) * 0.34, p * 0.42);
        enginePods.forEach(flame => { flame.material.opacity = Math.max(0.2, 1 - p * 0.72); });
        camera.position.x = cameraBaseX + Math.sin(introTime * 28) * 0.07;
        camera.position.y = (window.innerWidth / window.innerHeight < 0.72 ? 18 : 14) + Math.cos(introTime * 23) * 0.05;
        const capture = THREE.MathUtils.clamp(p, 0, 1);
        const apertureEase = capture * capture * (3 - 2 * capture);
        warpGate.visible = true;
        warpGate.scale.setScalar(0.04 + apertureEase * 0.96);
        warpGate.rotation.z = -t * 0.48;
        gateLight.intensity = 2 + apertureEase * 7;
      } else if (introTime < warpStart) {
        ship.visible = false;
        warpGate.visible = true;
        const p = THREE.MathUtils.clamp((introTime - swallowedEnd) / (warpStart - swallowedEnd), 0, 1);
        warpGate.scale.setScalar(1 + Math.sin(p * Math.PI) * 0.035);
        warpGate.rotation.z = -t * 0.48;
        gateLight.intensity = 9 + Math.sin(p * Math.PI) * 1.2;
      } else if (introTime < emergeEnd) {
        ship.visible = true;
        warpGate.visible = true;
        const p = THREE.MathUtils.clamp((introTime - warpStart) / (emergeEnd - warpStart), 0, 1);
        const eased = p * p * (3 - 2 * p);
        const exitPosition = new THREE.Vector3(0, -0.55, 4.65);
        ship.position.lerpVectors(gateExitPosition, exitPosition, eased);
        ship.scale.setScalar(ship.userData.dockScale * THREE.MathUtils.lerp(0.30, 1.12, eased));
        // Hold a stable nose-forward attitude while the craft clears the aperture.
        ship.rotation.set(Math.PI / 2, 0, 0);
        const apertureClose = eased * eased * (3 - 2 * eased);
        warpGate.scale.setScalar(1 - apertureClose * 0.82);
        warpGate.rotation.z = -t * 0.48;
        gateLight.intensity = 9 * (1 - apertureClose * 0.72);
      } else if (introTime < introEnd) {
        const p = THREE.MathUtils.clamp((introTime - emergeEnd) / (introEnd - emergeEnd), 0, 1);
        const eased = p * p * (3 - 2 * p);
        ship.visible = true;
        ship.position.lerpVectors(new THREE.Vector3(0, -0.55, 4.65), dockPosition, eased);
        ship.scale.setScalar(ship.userData.dockScale * THREE.MathUtils.lerp(1.12, 1, eased));
        // After emerging nose-first toward the viewer, yaw the craft around to face A1 (-Z), then settle and wait.
        ship.rotation.set(THREE.MathUtils.lerp(Math.PI / 2, -Math.PI / 2, eased), 0, 0);
        warpGate.scale.setScalar(0.18 * (1 - eased) + 0.02);
        gateLight.intensity = 2.5 * (1 - eased);
      } else {
        camera.position.set(cameraBaseX * (window.innerWidth / window.innerHeight < 0.72 ? 1.08 : 1), window.innerWidth / window.innerHeight < 0.72 ? 18 : 14, cameraTarget.z + (cameraBaseZ - cameraTarget.z) * (window.innerWidth / window.innerHeight < 0.72 ? 1.08 : 1));
        camera.lookAt(cameraTarget);
        introActive = false;
        ship.visible = true;
        ship.position.copy(dockPosition);
        ship.scale.setScalar(ship.userData.dockScale);
        ship.rotation.set(-Math.PI / 2, 0, 0);
        warpGate.visible = false;
        login.disabled = false;
        login.classList.remove("ship-intro");
        login.classList.add("ship-ready");
      }
    }

    if (launchStartedAt !== null) {
      const elapsed = t - launchStartedAt;
      const p = THREE.MathUtils.clamp(elapsed / 2.3, 0, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      const ignition = THREE.MathUtils.clamp(elapsed / 0.42, 0, 1);
      const burst = Math.sin(Math.min(1, elapsed / 0.7) * Math.PI);
      ship.visible = p < 1;
      ship.position.lerpVectors(dockPosition, gateExitPosition, eased);
      ship.scale.setScalar(ship.userData.dockScale * (1 + eased * 3.4));
      ship.rotation.set(-Math.PI / 2 + Math.sin(p * Math.PI) * 0.12, Math.sin(p * Math.PI * 1.4) * 0.08, eased * 0.42);
      enginePods.forEach((flame, i) => {
        flame.material.opacity = Math.min(1, 0.72 + ignition * 0.28);
        flame.scale.set(1 + ignition * 0.25, (1.3 + ignition * 3.8) * (1 + Math.sin(elapsed * 34 + i) * 0.12), 1);
      });
      reactorLight.intensity = 8 + ignition * 9 + Math.sin(elapsed * 28) * 2.2;
      shipLight.intensity = 7 + ignition * 8 + Math.sin(elapsed * 25) * 2;
      departureFx.visible = true;
      departureFx.position.copy(ship.position);
      departureFx.scale.setScalar(0.7 + p * 3.2);
      departureRing.scale.setScalar(0.22 + p * 3.5);
      departureHalo.scale.setScalar(0.16 + p * 4.8);
      departureRing.material.opacity = Math.max(0, 0.95 * (1 - p));
      departureHalo.material.opacity = Math.max(0, 0.6 * (1 - p));
      departureLight.intensity = 18 * (1 - p) + burst * 14;
      streaks.material.opacity = Math.max(0, 0.95 * (1 - p * 0.72));
      const positions = streakGeometry.attributes.position.array;
      for (let i = 0; i < 96; i++) {
        const base = i * 6;
        const stretch = 1 + p * 5.5;
        positions[base + 3] = positions[base] * (1.9 + stretch);
        positions[base + 4] = positions[base + 1] * (1.9 + stretch);
        positions[base + 5] = positions[base + 2] + 1.2 + p * 10;
      }
      streakGeometry.attributes.position.needsUpdate = true;
      const cameraKick = Math.sin(Math.min(1, elapsed / 0.5) * Math.PI) * 0.34;
      camera.position.z = cameraBaseZ + cameraKick - p * 1.25;
      camera.position.y = (window.innerWidth / window.innerHeight < 0.72 ? 18 : 14) + Math.sin(elapsed * 19) * 0.035;
      if (p >= 1) {
        ship.visible = false;
        departureFx.visible = false;
      }
    }

    if (!reducedMotion) {
      disk.rotation.z = -0.22 + t * 0.055;
      photonRing.rotation.z = -0.22 + t * 0.055;
      photonGlow.rotation.z = -0.22 + t * 0.055;
      secondaryPhotonRing.rotation.z = -0.22 - t * 0.035;
      innerPhotonRim.rotation.z = -0.22 + t * 0.07;
      outerCorona.rotation.z = t * 0.018;
      upperDisk.rotation.z = 0.035 - t * 0.032;
      lensingArc.rotation.z = Math.sin(t * 0.12) * 0.006;
      lensingArcLower.rotation.z = -Math.sin(t * 0.12) * 0.006;
      dust.rotation.z = t * 0.08;
      starLayers[0].rotation.y = t * 0.0015;
      starLayers[1].rotation.y = -t * 0.003;
    }
    if (!reducedMotion && !introActive && launchStartedAt === null) {
      ship.position.y = -1.25 + Math.sin(t * 0.8) * 0.035;
      const pulse = (shipAwake ? 1.18 : 0.82) + Math.sin(t * (shipAwake ? 8 : 4.8)) * (shipAwake ? 0.22 : 0.1);
      for (const flame of enginePods) flame.scale.set(1, pulse, 1);
      reactorLight.intensity = shipAwake ? 4.8 + Math.sin(t * 4) * 0.28 : 2.2 + Math.sin(t * 2.5) * 0.2;
    }
    if (warpStartedAt !== null) {
      const p = THREE.MathUtils.clamp((t - warpStartedAt) / 1.25, 0, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      warpGate.scale.setScalar(0.08 + eased * 0.92);
      warpGate.rotation.z = t * 0.16;
      gateLight.intensity = 12 + Math.sin(t * 7) * 2.8;
      gateRimPulse.material.opacity = 0.2 + (0.5 + 0.5 * Math.sin(t * 8)) * 0.3;
      shipLight.intensity = 5.2 + Math.sin(t * 11) * 1.6;
      reactorLight.intensity = 6.8 + Math.sin(t * 13) * 1.4;
      if (p >= 1) warpGate.scale.setScalar(1);
    }
    renderer.render(scene, camera);
    scheduleAnimationFrame();
  }
  if (reducedMotion) {
    ship.position.copy(dockPosition);
    ship.scale.setScalar(ship.userData.dockScale);
    login.disabled = false;
    login.classList.remove("ship-intro");
    login.classList.add("ship-ready");
  } else {
    login.disabled = true;
    login.classList.add("ship-intro");
  }
  if (reducedMotion) {
    // Render one stable frame; user-triggered state changes render explicitly.
    renderer.render(scene, camera);
  } else {
    scheduleAnimationFrame();
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      pageVisible = false;
      clock.stop();
      if (animationFrameId) {
        cancelAnimationFrame(animationFrameId);
        animationFrameId = 0;
      }
    } else {
      const elapsedBeforePause = clock.elapsedTime;
      clock.start();
      // THREE.Clock.start() resets elapsedTime; preserve animation progress across tab switches.
      clock.elapsedTime = elapsedBeforePause;
      pageVisible = true;
      if (reducedMotion) renderer.render(scene, camera);
      else scheduleAnimationFrame();
    }
  });
})();
