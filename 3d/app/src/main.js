import * as THREE from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { Heron } from "./heron.js";
import { COVE, GATES, LAST, PAVILION, pose, setLight, TIERS, TOWER } from "./journey.js";
import { plain, sky, textures, U, Water } from "./materials.js";
import { ambience, ring } from "./sound.js";
import { loadDawn, loadDusk, loadGates, loadTower } from "./world.js";

const $ = (s) => document.querySelector(s);
const root = document.documentElement;
const { damp, clamp, smoothstep } = THREE.MathUtils;
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const lite = matchMedia("(pointer: coarse)").matches || innerWidth < 700;

// Same photographs, order and wording as the Off the Clock strip on the main site.
const PHOTOS = [
  ["skandagiri.mp4", "Skandagiri", "2023", "Sunrise above the cloud line"],
  ["tennis.jpg", "Bengaluru", "2023", "Mid-serve, airborne against the court screen"],
  ["thrissur.jpg", "Thrissur", "2026", "Parasols and gold ornament at Pooram"],
  ["nusapenida.jpg", "Nusa Penida", "2024", "Snorkelling over a reef"],
  ["coldplay.jpg", "Navi Mumbai", "2025", "Lit wristbands in a crowd"],
  ["jatayu.mp4", "Jatayu", "2025", "A giant stone eagle against an overcast sky"],
  ["halloween.jpg", "Home", "2022", "A mask and a paper lantern"],
  ["maravanthe.jpg", "Maravanthe", "2023", "Black rock and a sunset over the sea"],
  ["edsheeran.mp4", "Mumbai", "2024", "A stage washed in violet"],
];
const photoUrl = (file) => new URL(`../img/otc-${file}`, location.href).href;

const clock = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });
const tick = () => ($(".clock").textContent = clock.format(new Date()));
tick();
setInterval(tick, 10000);

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas: $("#lake"), antialias: false, powerPreference: "high-performance" });
  sail();
} catch {
  plainPage();
}

// Without WebGL, or if the lake cannot be fetched, the page simply reads top to bottom.
function plainPage() {
  renderer?.setAnimationLoop(null);
  root.classList.remove("live", "arriving", "at-start", "dark", "viewing");
  document.querySelectorAll(".pane").forEach((el) => el.removeAttribute("style"));
  document.querySelectorAll(".bar button, .small button").forEach((el) => (el.hidden = true));
  $("h1").insertAdjacentHTML("beforebegin", '<img src="og.jpg" alt="A heron on a stone ruin in a misty lake at dawn">');
  $("[data-lanterns]").innerHTML = PHOTOS.map(([f, place, year, alt]) => `<img src="${photoUrl(f.replace(".mp4", "-poster.jpg"))}" alt="${alt}. ${place}, ${year}" loading="lazy">`).join("");
}

function sail() {
  root.classList.add("live", "arriving", "at-start");
  const sections = [...document.querySelectorAll("main section")];
  const panes = sections.map((s) => s.firstElementChild);

  // --- stage ------------------------------------------------------------------
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0, 1); // switches on the shared air shader
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 4000);
  camera.layers.enable(1);
  const sun = new THREE.DirectionalLight();
  sun.castShadow = true;
  sun.shadow.mapSize.setScalar(lite ? 1024 : 2048);
  Object.assign(sun.shadow.camera, { left: -17, right: 17, top: 17, bottom: -17, near: 1, far: 130 });
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.035;
  const ambient = new THREE.HemisphereLight();
  const dome = sky();
  const water = new Water();
  scene.add(sun, sun.target, ambient, dome, water);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.info.autoReset = false;

  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: lite ? 2 : 4 }));
  const bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.2, 0.6, 1.0);
  const print = new ShaderPass({
    uniforms: { tDiffuse: { value: null }, uTime: U.uTime, uBank: { value: new THREE.Vector4() }, uBankColor: { value: new THREE.Color() } },
    vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: /* glsl */ `
      varying vec2 vUv; uniform sampler2D tDiffuse; uniform float uTime; uniform vec4 uBank; uniform vec3 uBankColor;
      void main() {
        vec3 c = texture2D(tDiffuse, vUv).rgb;
        // A bank of mist gathers behind the words.
        float bank = uBank.x * smoothstep(0.56, 0.02, vUv.x) + uBank.y * smoothstep(0.66, 0.2, vUv.y) + uBank.z * smoothstep(0.8, 0.95, vUv.y) * smoothstep(uBank.w, uBank.w + 0.3, vUv.x);
        c = mix(c, uBankColor, min(bank, 0.88));
        vec2 q = vUv - 0.5;
        c *= 1.0 - dot(q, q) * 0.34;
        // Film shoulder: colours stay as painted until they near white, then roll off.
        c = mix(c, 0.62 + 0.38 * tanh((c - 0.62) / 0.38), step(0.62, c));
        c = mix(12.92 * c, 1.055 * pow(max(c, 1e-5), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        c = mix(c, c * c * (3.0 - 2.0 * c), 0.22);
        float g = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 61.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
        gl_FragColor = vec4(c + g * 0.026, 1.0);
      }`,
  });
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(bloom);
  composer.addPass(print);

  let tall = false, dawn, tower, dusk, heron, quality = Math.min(devicePixelRatio, lite ? 1.6 : 2);
  let W = 1, H = 1;
  function resize() {
    // The canvas is as tall as the screen without browser bars, so it holds still when they slide away.
    const w = (W = $("#lake").clientWidth), h = (H = $("#lake").clientHeight);
    tall = w < h;
    camera.aspect = w / h;
    // Keep a sensible width of scene on narrow screens.
    camera.fov = tall ? 50 : clamp(35 * Math.pow(1.6 / camera.aspect, 0.35), 30, 44);
    renderer.setPixelRatio(quality);
    renderer.setSize(w, h, false);
    composer.setPixelRatio(quality);
    composer.setSize(w, h);
    bloom.setSize((w * quality) / 2, (h * quality) / 2);
    const mirror = (lite ? 0.45 : 0.6) * quality;
    water.resize(w * mirror, h * mirror);
    dawn?.layName(tall);
  }
  addEventListener("resize", () => {
    if (W !== $("#lake").clientWidth || H !== $("#lake").clientHeight) resize();
    read();
  });
  resize();

  // --- where we are -------------------------------------------------------------
  let target = 0, p = 0, landed = false, loaded = 0;
  const veil = $(".veil");
  const height = () => sections[0].offsetHeight;
  const read = () => {
    const h = height();
    target = clamp((scrollY - (h - innerHeight) / 2) / h, 0, LAST);
    if (still) target = Math.round(target);
  };
  addEventListener("scroll", read, { passive: true });
  const scrollFor = (i) => (i ? height() * i + (height() - innerHeight) / 2 : 0);

  // Long jumps would mean racing through stone; let the mist close and open instead.
  let jumping = false;
  function jump() {
    jumping = true;
    veil.classList.remove("clear");
    setTimeout(() => {
      p = target;
      heron?.perch(perchFor(p));
      jumping = false;
    }, 720);
  }
  document.addEventListener("click", (e) => {
    const link = e.target.closest('a[href^="#"]');
    const i = link ? sections.findIndex((s) => "#" + s.id === link.hash) : -1;
    if (i < 0) return;
    e.preventDefault();
    goTo(i);
    history.replaceState(null, "", i ? link.hash : location.pathname);
  });
  function goTo(i) {
    closePhoto();
    scrollTo({ top: scrollFor(i), behavior: "instant" });
    read();
  }
  // Tabbing to a link in another section should land in the middle of that section.
  document.addEventListener("focusin", (e) => {
    const i = sections.indexOf(e.target.closest("section"));
    if (i >= 0 && Math.abs(target - i) > 0.3 && e.target.matches(":focus-visible")) goTo(i);
  });

  // --- the heron's perches ---------------------------------------------------------
  const perches = {};
  const V = (x, y, z) => new THREE.Vector3(x, y, z);
  function perchFor(at) {
    const i = Math.round(at);
    if (i < 1) return perches.ruin;
    if (i === 1) return perches.word;
    if (i <= 6) return Object.assign(perches.circle, { round: V(TOWER.x, TIERS[i - 2] + 1.4, TOWER.z) });
    if (i === 7) return perches.crown;
    if (i <= 12) return perches.gates[clamp(i - 9, 0, 3)];
    if (i === 13) return perches.lantern;
    return perches.roof;
  }

  // --- touchable things ----------------------------------------------------------------
  const hot = []; // { mesh, act, over }
  const ghost = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
  function touchable(geometry, position, act, over) {
    const m = new THREE.Mesh(geometry, ghost);
    m.position.copy(position);
    m.layers.set(2);
    scene.add(m);
    hot.push(Object.assign(m, { act, over }));
    return m;
  }
  const ray = new THREE.Raycaster();
  ray.layers.set(2);
  const pointer = new THREE.Vector2(0, 0), lean = new THREE.Vector2(), lake = new THREE.Plane(V(0, 1, 0), 0), spot = V(0, 0, 0);
  let under = null, lastSpot = V(0, 0, 1e4);
  function aim(e) {
    pointer.set((e.clientX / W) * 2 - 1, 1 - (e.clientY / H) * 2);
    ray.setFromCamera(pointer, camera);
    return ray.intersectObjects(hot, false).find((h) => h.distance < 60)?.object ?? null;
  }
  addEventListener("pointermove", (e) => {
    const on = e.target === $("#lake") || e.target.closest?.("main") ? aim(e) : null;
    if (on !== under) {
      under?.over?.(false);
      on?.over?.(true);
      under = on;
      $("#lake").classList.toggle("point", !!on);
    }
    // A hand trailed in the water.
    if (!still && !on && ray.ray.intersectPlane(lake, spot) && spot.distanceTo(camera.position) < 45 && spot.distanceTo(lastSpot) > 0.55 + spot.distanceTo(camera.position) * 0.05) {
      water.ripple(spot.x, spot.z, 0.1);
      lastSpot.copy(spot);
    }
  });
  $("#lake").addEventListener("click", (e) => {
    const on = aim(e);
    if (on) on.act();
    else if (open >= 0) closePhoto();
    else if (ray.ray.intersectPlane(lake, spot)) water.ripple(spot.x, spot.z, 0.42);
  });

  // --- a tennis ball, for whoever notices it -------------------------------------------------
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.075, 24, 16), plain({ vertexColors: false, color: "#c3d72e", roughness: 0.95 }));
  ball.position.set(-2.1, 0.03, -12.2);
  ball.velocity = V(0, 0, 0);
  const ballTarget = touchable(new THREE.SphereGeometry(0.28), ball.position, () => {
    const away = ball.position.clone().sub(camera.position).setY(0).normalize();
    ball.velocity.set(away.x * 3.4 + (Math.random() - 0.5) * 2, 3.6, away.z * 3.4);
    water.ripple(ball.position.x, ball.position.z, 0.5);
  });
  function bounce(dt, t) {
    const v = ball.velocity, q = ball.position;
    if (v.y || q.y > 0.05) {
      v.y -= 9.8 * dt;
      q.addScaledVector(v, dt);
      ball.rotation.x += dt * 9;
      if (q.y < 0.03 && v.y < 0) {
        water.ripple(q.x, q.z, 0.4);
        q.y = 0.03;
        if (v.y > -1.3) v.set(0, 0, 0);
        else v.multiply(V(0.72, -0.62, 0.72));
      }
    } else q.y = 0.025 + Math.sin(t * 1.3) * 0.008;
    ballTarget.position.copy(q);
  }

  // --- the bell ---------------------------------------------------------------------------------
  const swing = { a: 0, v: 0 };
  let tolls = 0;
  function toll() {
    swing.v += 2.6;
    ring();
    tolls = 5;
  }
  $(".ring").hidden = false;
  $(".ring").onclick = toll;

  const sound = $(".sound");
  sound.hidden = false;
  sound.onclick = () => {
    const on = sound.getAttribute("aria-pressed") !== "true";
    sound.setAttribute("aria-pressed", on);
    sound.textContent = on ? "Sound on" : "Sound off";
    ambience(on);
  };

  // --- photographs -----------------------------------------------------------------------------------
  let open = -1, openness = 0, hold = 0;
  const strip = $(".photo");
  $("[data-lanterns]").append(
    "Open a lantern: ",
    ...PHOTOS.flatMap(([, place], i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = place;
      b.onclick = () => openPhoto(i);
      b.onpointerenter = () => (dusk.lanterns[i].paper.uHover.value = 1);
      b.onpointerleave = () => (dusk.lanterns[i].paper.uHover.value = 0);
      return i ? [", ", b] : [b];
    }),
  );
  function openPhoto(i) {
    if (!dusk) return;
    if (open >= 0) release(open);
    else hold = scrollY;
    open = (i + PHOTOS.length) % PHOTOS.length;
    const [file, place, year, alt] = PHOTOS[open], l = dusk.lanterns[open], mat = l.paper;
    strip.firstElementChild.textContent = `${place}, ${year}. ${alt}.`;
    strip.hidden = false;
    root.classList.add("viewing");
    const show = (tex, w, h) => {
      if (dusk.lanterns[open] !== l) return tex.dispose();
      tex.colorSpace = THREE.SRGBColorSpace;
      const k = 0.74 / 0.97 / (w / h);
      if (k < 1) mat.uCell.value.set((1 - k) / 2, 0, k, 1);
      else mat.uCell.value.set(0, (1 - 1 / k) / 2, 1, 1 / k);
      mat.uPhoto.value = l.large = tex;
    };
    if (file.endsWith("mp4") && !still) {
      const v = Object.assign(document.createElement("video"), { src: photoUrl(file), muted: true, loop: true, playsInline: true });
      l.video = v;
      v.play().then(() => show(new THREE.VideoTexture(v), v.videoWidth, v.videoHeight)).catch(() => {});
    } else if (!file.endsWith("mp4")) textures.load(photoUrl(file), (t) => show(t, t.image.width, t.image.height));
  }
  function release(i) {
    const l = dusk.lanterns[i];
    l.paper.uPhoto.value = l.atlas[0];
    l.paper.uCell.value.copy(l.atlas[1]);
    l.large?.dispose();
    l.video?.pause();
    l.large = l.video = null;
  }
  function closePhoto() {
    if (open < 0) return;
    release(open);
    open = -1;
    strip.hidden = true;
    root.classList.remove("viewing");
  }
  strip.addEventListener("click", (e) => {
    const step = e.target.dataset.step;
    if (step) +step ? openPhoto(open + +step) : closePhoto();
  });
  addEventListener("keydown", (e) => {
    if (open < 0) return;
    if (e.key === "Escape") closePhoto();
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") openPhoto(open + (e.key === "ArrowRight" ? 1 : -1));
  });

  // --- one frame ----------------------------------------------------------------------------------------
  const view = { eye: V(0, 0, 0), look: V(0, 0, 0), shift: new THREE.Vector2() };
  const near = { eye: V(0, 0, 0), look: V(0, 0, 0) };
  let litTo = -10, last = 0, current = -1, night = null, dripped = 0;

  function frame(ms) {
    const dt = Math.min((ms - last) / 1000 || 0, 0.1);
    last = ms;
    if (document.hidden) return;
    const t = (U.uTime.value += still ? 0 : dt);

    // Reading place, not raw scroll: linger on each section, travel between them.
    const reach = Math.min(target, loaded);
    if (!jumping && (Math.abs(target - p) > 1.7 || target > loaded + 0.5)) jump();
    if (!jumping) p = still ? reach : damp(p, reach, 3.2, dt);
    const i = Math.min(Math.floor(p), LAST - 1), f = p - i;
    const q = i + f + (smoothstep(f, 0, 1) - f) * 0.75;
    if (!jumping && landed && target <= loaded + 0.5) veil.classList.add("clear");

    pose(q, tall, view);
    lean.x = damp(lean.x, still ? 0 : pointer.x, 2, dt);
    lean.y = damp(lean.y, still ? 0 : pointer.y, 2, dt);

    if (open >= 0) {
      if (Math.abs(scrollY - hold) > innerHeight * 0.25) closePhoto(); // scrolling on puts the lantern back
    }
    openness = damp(openness, open >= 0 ? 1 : 0, 3.4, dt);
    if (open >= 0) {
      const l = dusk.lanterns[open], s = l.scale.x;
      const d = (tall ? 2.05 : 2.3) * s;
      const c = V(Math.sin(l.turn), 0, Math.cos(l.turn));
      near.look.copy(l.position).add(V(0, 0.6 * s, 0));
      near.eye.copy(near.look).addScaledVector(c, d);
    }
    const o = openness * openness * (3 - 2 * openness);
    if (o > 0.001) {
      view.eye.lerp(near.eye, o);
      view.look.lerp(near.look, o);
      view.shift.multiplyScalar(1 - o).y += 0.03 * o;
    }

    camera.position.copy(view.eye);
    if (!still) camera.position.y += Math.sin(t * 0.55) * 0.035;
    camera.lookAt(view.look);
    camera.translateX(lean.x * 0.28 * (1 - o * 0.8));
    camera.translateY(lean.y * 0.12 * (1 - o * 0.8));
    camera.rotateY(-lean.x * 0.022);
    camera.rotateX(lean.y * 0.012);
    if (!still) camera.rotateZ(Math.sin(t * 0.41) * 0.0028);
    camera.setViewOffset(W, H, -view.shift.x * W, view.shift.y * H, W, H);
    camera.updateMatrixWorld();
    dome.position.copy(camera.position);

    const dark = setLight(q, sun, ambient);
    // Shadows only need to follow the place in front of us.
    const focus = q < 1.4 ? V(0, 0, -10) : q < 7.6 ? TOWER.clone().setY(q < 2 ? 8 : view.look.y - 2) : q < 12.6 ? V(view.look.x, 2, view.look.z) : q < 13.4 ? COVE : PAVILION;
    sun.target.position.copy(focus);
    sun.position.copy(focus).addScaledVector(U.uSun.value, 60);

    if (dawn) {
      dawn.ruin.visible = q < 2.2;
      dawn.name.visible = q < 2 || (q > 6.5 && q < 7.9);
      const goal = perchFor(target);
      if (landed) still ? goal !== heron.goal && heron.perch(goal) : heron.go(goal);
      if (!still) heron.update(dt, t);
      heron.visible = !(still && goal.round);
      heronTarget.position.copy(heron.position);
      bounce(dt, t);
      ball.visible = q < 1.9;
      // Water finds its own reasons to move.
      if (!still && t - dripped > 2.7) {
        dripped = t;
        const ahead = camera.getWorldDirection(V(0, 0, 0));
        const r = 7 + Math.random() * 16, a = (Math.random() - 0.5) * 0.9;
        water.ripple(camera.position.x + (ahead.x * Math.cos(a) - ahead.z * Math.sin(a)) * r, camera.position.z + (ahead.z * Math.cos(a) + ahead.x * Math.sin(a)) * r, 0.12);
      }
    }
    if (tower) {
      tower.group.visible = q < 8.3;
      const k = clamp(Math.floor(p + 0.42) - 2, -1, 4);
      litTo = still ? (k < 0 ? 0 : TIERS[k] + 0.9) : damp(litTo, k < 0 ? 0 : TIERS[k] + (k === 4 ? 3.4 : 0.9), 2.4, dt);
      tower.light(litTo);
    }
    if (dusk) {
      dusk.group.visible = q > 11.9;
      dusk.rock.uLamp.value = dark;
      dusk.lanterns.forEach((l, k) => {
        const w = still ? 0 : 1;
        l.position.set(l.home.x + Math.sin(t * 0.11 + k * 2.1) * 0.35 * w, l.home.y + Math.sin(t * 0.9 + k) * 0.022 * w, l.home.z + Math.cos(t * 0.13 + k) * 0.3 * w);
        l.rotation.set(Math.sin(t * 0.8 + k * 1.7) * 0.02 * w, l.turn + Math.sin(t * 0.17 + k) * 0.1 * w * (k === open ? 0 : 1), Math.sin(t * 0.7 + k) * 0.02 * w);
        l.paper.uOpen.value = damp(l.paper.uOpen.value, k === open ? 1 : 0, 4, dt);
        l.hot.position.copy(l.position).add(V(0, 0.6, 0));
      });
      swing.v += (-swing.a * 11 - swing.v * 0.32) * dt;
      swing.a += swing.v * dt;
      dusk.bell.rotation.x = swing.a * 0.42;
      if (tolls && Math.random() < dt * 2.4) {
        // The note goes out across the water.
        tolls--;
        for (const s of [-1, 1]) water.ripple(PAVILION.x + 7.6 + Math.random() * 2, PAVILION.z + 4.5 + s * (1 + Math.random() * 2), 0.5);
      }
      dusk.boat.rotation.z = Math.sin(t * 0.8) * 0.03;
      dusk.boat.position.y = 0.02 + Math.sin(t * 0.9) * 0.02;
    }

    // --- words
    const here = Math.round(p);
    panes.forEach((el, k) => {
      const d = Math.abs((still ? target : p) - k), a = jumping ? 0 : 1 - smoothstep(d, 0.26, 0.47);
      if (el.shown === a) return;
      el.shown = a;
      el.style.opacity = a;
      el.classList.toggle("on", a > 0.01);
    });
    if (here !== current) {
      current = here;
      root.classList.toggle("at-start", here === 0);
      const nav = here < 2 ? null : here < 8 ? "#experience" : here < 13 ? "#writing" : here === 13 ? "#offtheclock" : "#contact";
      document.querySelectorAll(".bar nav a").forEach((a) => (a.hash === nav ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current")));
    }
    if (night !== dark > 0.5) {
      night = dark > 0.5;
      root.classList.toggle("dark", night);
      $('meta[name="theme-color"]').content = night ? "#0d1628" : "#aebdc4";
    }
    // Mist behind the words, and behind the menu. On the first screen it is deep water instead, under pale type.
    const words = (panes[here].shown ?? 0) * (1 - o), first = here === 0;
    const { uBank, uBankColor } = print.uniforms;
    uBank.value.set(tall || first ? 0 : 0.66 * words, first ? 0.6 * words : tall ? 0.72 * words : 0, first ? 0 : tall ? 0.86 : 0.7, tall ? -0.4 : 0.2);
    uBankColor.value.copy(U.uHorizon.value).lerp(U.uDeep.value, first ? 1 : dark * 0.75);

    renderer.info.reset();
    renderer.shadowMap.needsUpdate = true;
    water.reflect(renderer, scene, camera);
    composer.render(dt);
    pace(ms);
  }

  // Give up resolution, never smoothness.
  let since = 0, frames = 0;
  function pace(ms) {
    if (import.meta.env.MODE === "test") return;
    if (!landed || ms - since > 4000) return (since = ms), (frames = 0);
    if (++frames < 50) return;
    const each = (ms - since) / frames;
    since = ms;
    frames = 0;
    if (each > 24 && quality > 0.6) {
      quality = Math.max(0.6, quality * 0.8);
      resize();
    }
  }

  // --- arrivals: dawn first, the rest while the reader looks around -------------------------------------------
  const add = async (place) => {
    await renderer.compileAsync(place.group, camera, scene);
    scene.add(place.group);
    return place;
  };
  let heronTarget;
  (async () => {
    dawn = await add(await loadDawn(lite));
    dawn.layName(tall);
    const top = dawn.ruin.localToWorld(V(1.42, 3, -0.12)), probe = new THREE.Raycaster(top, V(0, -1, 0));
    dawn.ruin.updateMatrixWorld(true);
    const feet = probe.intersectObject(dawn.ruin, true)[0]?.point ?? top.setY(1.8);
    const [a, b] = dawn.words;
    perches.ruin = { at: feet, face: 0.5 };
    perches.word = { at: b.localToWorld(V(0.62, 0, 0)).setY(new THREE.Box3().setFromObject(b).max.y), face: Math.PI };
    perches.circle = { radius: 7.4, round: TOWER };
    perches.crown = { at: TOWER.clone().add(V(0.78, 16.36, 0.35)), face: 2.2 };
    perches.gates = GATES.map(([x, z, r, s]) => ({ at: V(x + Math.cos(r) * 1.1 * s, 6.98 * s, z - Math.sin(r) * 1.1 * s), face: r + 0.4 }));
    perches.lantern = { at: V(COVE.x - 6, 1.26, COVE.z - 4.6), face: 0.6 };
    perches.roof = { at: PAVILION.clone().add(V(4.9, 1.17, 1.2)), face: 0.2 };
    heron = new Heron(dawn.parts);
    heronTarget = touchable(new THREE.SphereGeometry(0.75), heron.position, () => {
      const goal = heron.goal;
      if (goal.round || heron.route) return;
      // Startled: once around, then back.
      heron.go({ round: goal.at.clone().setY(goal.at.y + 3), radius: 6 });
      setTimeout(() => heron.go(perchFor(target)), 5200);
    });
    heron.perch(perches.ruin);
    scene.add(heron, ball);
    read();
    if (location.hash) {
      const i = sections.findIndex((s) => "#" + s.id === location.hash);
      if (i > 0) goTo(i);
    }
    await document.fonts.ready;
    loaded = 1.4;
    landed = true;
    root.classList.remove("arriving");

    tower = await add(await loadTower(lite));
    TIERS.forEach((y, i) => touchable(new THREE.CylinderGeometry(2, 2, 2.1, 8), TOWER.clone().setY(y - 0.4), () => goTo(i + 2)));
    loaded = 7.6;
    const gates = await add(await loadGates(lite));
    GATES.forEach(([x, z, r, s]) => (touchable(new THREE.BoxGeometry(6 * s, 1.6 * s, 0.9), V(x, 6.2 * s, z), () => (location.href = $("#writing a").href)).rotation.y = r));
    loaded = 12;
    dusk = await add(await loadDusk(lite, tower.parts));
    dusk.lanterns.forEach((l, i) => (l.hot = touchable(new THREE.BoxGeometry(1, 1.4, 1), l.position, () => (i === open ? closePhoto() : openPhoto(i)), (on) => (l.paper.uHover.value = on ? 1 : 0))));
    touchable(new THREE.SphereGeometry(0.75), PAVILION.clone().add(V(0, 3.4, 0)), toll, (on) => on && (swing.v += 0.25));
    loaded = LAST;
  })().catch(plainPage);

  renderer.setAnimationLoop(frame);

  if (import.meta.env.MODE === "test")
    window.lake = {
      renderer, U,
      go: (at) => (scrollTo({ top: height() * at + (at ? (height() - innerHeight) / 2 : 0), behavior: "instant" }), read()),
      settle: (at) => ((p = target = at), heron.perch(perchFor(at)), (litTo = 99)),
      state: () => ({ p, quality, target, loaded, landed, open, flying: heron?.flying }),
      open: openPhoto, camera, scene, heron: () => heron,
      stop: () => renderer.setAnimationLoop(null),
      step: (ms) => frame(last + ms),
    };
}
