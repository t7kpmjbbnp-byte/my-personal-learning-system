/* SÁCH TRỜI — procedural Scene 1 cosmic backdrop.
 * Uses the page's existing global Three.js instance; no additional dependency or asset request.
 * The visual layer is deliberately data-agnostic: it never reads or writes learner state.
 */
(function attachSachTroiCosmicBackdrop(global) {
  "use strict";

  function makeNebulaTexture(THREE, colors, seed) {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 512;
    const context = canvas.getContext("2d");
    if (!context) return null;

    const gradient = context.createRadialGradient(256, 256, 8, 256, 256, 248);
    gradient.addColorStop(0, colors[0]);
    gradient.addColorStop(0.28, colors[1]);
    gradient.addColorStop(0.62, colors[2]);
    gradient.addColorStop(1, "rgba(0,0,0,0)");
    context.fillStyle = gradient;
    context.fillRect(0, 0, 512, 512);

    // Deterministic wisps keep the backdrop stable between reloads.
    let value = seed >>> 0;
    const random = () => {
      value = (value * 1664525 + 1013904223) >>> 0;
      return value / 4294967296;
    };
    for (let i = 0; i < 95; i += 1) {
      const angle = random() * Math.PI * 2;
      const radius = 45 + random() * 190;
      const x = 256 + Math.cos(angle) * radius;
      const y = 256 + Math.sin(angle) * radius * 0.58;
      const size = 2 + random() * 8;
      context.beginPath();
      context.fillStyle = colors[1].replace(/rgba\(([^)]+),\s*[\d.]+\)/, "rgba($1,0.10)");
      context.arc(x, y, size, 0, Math.PI * 2);
      context.fill();
    }

    const texture = new THREE.CanvasTexture(canvas);
    if ("colorSpace" in texture && THREE.SRGBColorSpace) texture.colorSpace = THREE.SRGBColorSpace;
    texture.needsUpdate = true;
    return texture;
  }

  function create(scene, THREE) {
    if (!scene || !THREE || typeof document === "undefined") return null;

    const layer = new THREE.Group();
    layer.name = "sach-troi-scene1-cosmic-backdrop";
    layer.renderOrder = -20;

    const clouds = [
      { x: -11.5, y: 5.4, z: -8.5, sx: 19, sy: 10, opacity: 0.31, seed: 17, colors: ["rgba(54,126,220,0.42)", "rgba(40,91,180,0.24)", "rgba(24,55,115,0.08)"] },
      { x: 10.2, y: 3.8, z: -10, sx: 17, sy: 11, opacity: 0.27, seed: 29, colors: ["rgba(160,83,190,0.34)", "rgba(112,59,164,0.20)", "rgba(64,37,115,0.07)"] },
      { x: -2.0, y: -8.5, z: -11.5, sx: 22, sy: 9, opacity: 0.22, seed: 43, colors: ["rgba(38,163,180,0.30)", "rgba(28,112,154,0.17)", "rgba(19,62,105,0.06)"] }
    ];

    for (const cloud of clouds) {
      const texture = makeNebulaTexture(THREE, cloud.colors, cloud.seed);
      if (!texture) continue;
      const material = new THREE.SpriteMaterial({
        map: texture,
        color: 0xc9dcff,
        transparent: true,
        opacity: cloud.opacity,
        depthWrite: false,
        depthTest: true,
        blending: THREE.AdditiveBlending,
        toneMapped: false
      });
      const sprite = new THREE.Sprite(material);
      sprite.position.set(cloud.x, cloud.y, cloud.z);
      sprite.scale.set(cloud.sx, cloud.sy, 1);
      sprite.renderOrder = -19;
      layer.add(sprite);
    }

    // A sparse, depth-layered dust field adds scale without competing with labels.
    const positions = [];
    const colors = [];
    let seed = 20261202;
    const random = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };
    const palette = [
      new THREE.Color(0x9bcfff),
      new THREE.Color(0xd9c6ff),
      new THREE.Color(0xffd9b0)
    ];
    for (let i = 0; i < 460; i += 1) {
      const radius = 8 + random() * 28;
      const angle = random() * Math.PI * 2;
      positions.push(
        Math.cos(angle) * radius,
        Math.sin(angle) * radius * 0.58,
        -4 - random() * 16
      );
      const color = palette[Math.floor(random() * palette.length)];
      colors.push(color.r, color.g, color.b);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    const dust = new THREE.Points(
      geometry,
      new THREE.PointsMaterial({
        size: 0.026,
        vertexColors: true,
        transparent: true,
        opacity: 0.34,
        sizeAttenuation: true,
        depthWrite: false
      })
    );
    dust.name = "sach-troi-scene1-cosmic-dust";
    dust.renderOrder = -18;
    layer.add(dust);

    scene.add(layer);
    return {
      group: layer,
      dispose() {
        layer.traverse((object) => {
          if (object.geometry) object.geometry.dispose();
          if (object.material) {
            const materials = Array.isArray(object.material) ? object.material : [object.material];
            for (const material of materials) {
              if (material.map) material.map.dispose();
              material.dispose();
            }
          }
        });
        scene.remove(layer);
      }
    };
  }

  global.SachTroiCosmicBackdrop = Object.freeze({ create });
})(window);
