// A live 3D figure for the test page, drawn into a small canvas that the page treats like a sprite.
//   Char3D.ready            Promise<boolean>: false when there is no WebGL (the page then uses sprites)
//   Char3D.render(h, s, t)  h = walking direction in WORLD terms, atan2(dy, dx), x east, y north;
//                           s = "walk" | "idle" | "talk" | "pickup" (pickup plays once and holds its
//                           last frame until the state changes; a state the figure lacks shows idle); t = seconds.
//   Char3D.clips            { name: seconds } of the clips the figure has
//   Char3D.setScale(k)      render at k times the pixels (for zoom): the canvas is then 200k x 240k and the page
//                           draws it into the same 200 x 240 place. Default 1.
//   Char3D.stride_m         metres per walk cycle, so the page can move the figure without sliding feet Returns a 200 x 240 canvas, transparent,
//                           orthographic camera at elevation 38 and yaw 11 degrees, 73 px per metre,
//                           ground point between the feet at pixel (100, 215).
//   Char3D.kind             "glb" when figure/character.glb loaded (built by fig3d_build.py: the painted man on
//                           a motion-capture skeleton, facts in figure/character.json), else "primitives":
//                           a jointed figure built here.
// three.js and its glTF loader are local files in vendor/.
'use strict';
(function () {
  const CW = 200, CH = 240, PPM = 73, GX = 100, GY = 215, HEIGHT = 1.8;
  const ELEV = 38 * Math.PI / 180, YAW = 11 * Math.PI / 180;
  const CE = Math.cos(ELEV), SE = Math.sin(ELEV), CY = Math.cos(YAW), SY = Math.sin(YAW);
  const here = (document.currentScript && document.currentScript.src || '').replace(/[^/]*$/, '');
  const script = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = here + src; s.onload = ok; s.onerror = no; document.head.appendChild(s); });
  let T, renderer, scene, cam, fig = null, glb = null, mixer, clips = {}, current = null, pin = null, pin0 = null;
  const api = window.Char3D = { kind: null, stride_m: 1.5, walk_period_s: 1.0, clips: { idle: 3.6, walk: 1.0 }, render, setScale(k) { if (renderer) renderer.setSize(CW * k, CH * k, false); }, ready: init().catch(e => { console.warn('Char3D off:', e && e.message || e); return false; }) };

  // world (x east, y north, z up) -> three (x, z, -y)
  const w2t = (x, y, z) => new T.Vector3(x, z, -y);

  async function init() {
    await script('vendor/three.min.js'); T = window.THREE;
    const c = document.createElement('canvas'); c.width = CW; c.height = CH;
    renderer = new T.WebGLRenderer({ canvas: c, alpha: true, antialias: true, preserveDrawingBuffer: true });
    renderer.setClearColor(0, 0); renderer.outputColorSpace = T.SRGBColorSpace;
    scene = new T.Scene();
    cam = new T.OrthographicCamera(-CW / 2 / PPM, CW / 2 / PPM, CH / 2 / PPM, -CH / 2 / PPM, 0.1, 40);
    const view = w2t(-SY * CE, CY * CE, -SE), up = w2t(-SY * SE, CY * SE, CE);
    const target = up.clone().multiplyScalar((GY - CH / 2) / PPM);        // the ground point lands (GY - CH/2) px below the middle
    cam.position.copy(target).addScaledVector(view, -10); cam.up.copy(up); cam.lookAt(target);
    scene.add(new T.HemisphereLight(0xe8ecf2, 0x8a7d6e, 2.3));
    const sun = new T.DirectionalLight(0xfff2dc, 1.5); sun.position.copy(w2t(-0.45, -0.55, 0.70)); scene.add(sun);   // upper left, as in the paintings
    fig = new T.Group(); scene.add(fig);
    try { await loadGlb(); } catch (e) { glb = null; }
    if (!glb) { buildPrimitives(); api.kind = 'primitives'; }
    return true;
  }

  async function loadGlb() {
    // the same model packed as base64 in a json file: some hosts do not serve .glb
    const packed = await fetch(here + 'figure/character.glb.json').then(r => r.ok ? r.json() : null).catch(() => null);
    if (!packed || !packed.glb_base64) return;
    await script('vendor/gltfloader.js');
    const bytes = Uint8Array.from(atob(packed.glb_base64), c => c.charCodeAt(0));
    const g = await new Promise((ok, no) => new window.THREE_GLTFLoader().parse(bytes.buffer, here + 'figure/', ok, no));
    const m = g.scene; m.updateMatrixWorld(true);
    const box = new T.Box3().setFromObject(m), k = HEIGHT / (box.max.y - box.min.y);
    m.scale.multiplyScalar(k); m.position.y -= box.min.y * k;              // 1.8 m tall, soles on the ground
    m.traverse(o => { if (o.isMesh) { o.frustumCulled = false; if (o.material) o.material.metalness = 0; } if (o.isBone && !pin) pin = o; });
    mixer = new T.AnimationMixer(m);
    for (const a of g.animations) for (const n of ['walk', 'idle', 'talk', 'pickup']) if (!clips[n] && a.name.toLowerCase() === n) clips[n] = mixer.clipAction(a);
    if (!clips.walk || !clips.idle) throw new Error('character.glb has no walk and idle clips');
    if (clips.pickup) { clips.pickup.setLoop(T.LoopOnce, 1); clips.pickup.clampWhenFinished = true; }
    api.clips = {}; for (const n in clips) api.clips[n] = +clips[n].getClip().duration.toFixed(3);
    api.walk_period_s = clips.walk.getClip().duration;
    const info = await fetch(here + 'figure/character.json').then(r => r.ok ? r.json() : null).catch(() => null);
    if (info && info.stride_m) api.stride_m = info.stride_m;
    const holder = new T.Group(); holder.add(m); fig.add(holder); glb = { m, holder };
    api.kind = 'glb';
  }

  // ---- the figure made here: boxes, cylinders and a sphere, with a coded walk and a breathing stand ----
  let P = null;
  function buildPrimitives() {
    const mat = c => new T.MeshLambertMaterial({ color: c });
    const skin = mat(0xa9744f), tunic = mat(0xcdb894), cloak = mat(0x4d6a66), boot = mat(0x5a3b22), hair = mat(0x241a14), belt = mat(0x4a2f1a), stripe = mat(0x7a2a22);
    const limb = (len, r0, r1, m) => { const g = new T.CylinderGeometry(r0, r1, len, 10); g.translate(0, -len / 2, 0); return new T.Mesh(g, m); };
    const joint = (x, y, z) => { const j = new T.Group(); j.position.set(x, y, z); return j; };
    const body = new T.Group(); fig.add(body);
    const hips = joint(0, 0.92, 0); body.add(hips);
    const torso = new T.Mesh(new T.CylinderGeometry(0.17, 0.2, 0.58, 12), tunic); torso.position.y = 0.33; torso.scale.z = 0.66; hips.add(torso);
    const skirt = new T.Mesh(new T.CylinderGeometry(0.2, 0.27, 0.46, 12, 1, true), tunic); skirt.position.y = -0.17; skirt.scale.z = 0.75; skirt.material.side = T.DoubleSide; hips.add(skirt);
    for (const s of [-1, 1]) { const st = new T.Mesh(new T.BoxGeometry(0.025, 0.95, 0.01), stripe); st.position.set(s * 0.085, 0.12, 0.137); hips.add(st); }
    const bl = new T.Mesh(new T.CylinderGeometry(0.205, 0.205, 0.05, 12), belt); bl.position.y = 0.07; bl.scale.z = 0.68; hips.add(bl);
    const chest = joint(0, 0.5, 0); hips.add(chest);
    const neck = limb(0.1, 0.05, 0.055, skin); neck.position.y = 0.16; chest.add(neck);
    const head = new T.Mesh(new T.SphereGeometry(0.115, 14, 12), skin); head.position.set(0, 0.26, 0.02); chest.add(head);
    const hr = new T.Mesh(new T.SphereGeometry(0.122, 14, 12, 0, 6.3, 0, 1.75), hair); hr.position.set(0, 0.268, 0.008); hr.rotation.x = -0.35; chest.add(hr);
    const beard = new T.Mesh(new T.SphereGeometry(0.075, 10, 8), hair); beard.position.set(0, 0.2, 0.075); beard.scale.set(1, 0.7, 0.6); chest.add(beard);
    // the cloak: over his left shoulder and down the back
    const ck = new T.Mesh(new T.CylinderGeometry(0.2, 0.27, 0.62, 12, 1, true, Math.PI * 0.35, Math.PI * 1.15), cloak); ck.material.side = T.DoubleSide; ck.position.set(0.03, -0.2, -0.02); ck.scale.z = 0.8; chest.add(ck);
    const cs = new T.Mesh(new T.SphereGeometry(0.11, 10, 8), cloak); cs.position.set(0.19, 0.03, 0); cs.scale.set(1.1, 0.7, 1.2); chest.add(cs);
    const arm = s => { const sh = joint(s * 0.23, 0.02, 0); chest.add(sh); sh.add(limb(0.29, 0.05, 0.045, tunic)); const el = joint(0, -0.29, 0); sh.add(el); el.add(limb(0.25, 0.043, 0.038, tunic));
      const hand = new T.Mesh(new T.SphereGeometry(0.045, 8, 8), skin); hand.position.y = -0.29; el.add(hand); return { sh, el }; };
    const leg = s => { const hp = joint(s * 0.09, 0, 0); hips.add(hp); hp.add(limb(0.42, 0.075, 0.058, skin)); const kn = joint(0, -0.42, 0); hp.add(kn); kn.add(limb(0.36, 0.055, 0.042, skin));
      const ft = new T.Mesh(new T.BoxGeometry(0.095, 0.13, 0.25), boot); ft.position.set(0, -0.40, 0.055); kn.add(ft); const cuff = limb(0.1, 0.05, 0.052, boot); cuff.position.y = -0.3; kn.add(cuff); return { hp, kn }; };
    P = { body, hips, chest, R: { arm: arm(-1), leg: leg(-1) }, L: { arm: arm(1), leg: leg(1) } };   // forward is +Z in three, so his right is -X
    api.stride_m = 4 * 0.84 * Math.sin(0.44) * 0.5 * 1.02; api.walk_period_s = 1.0;
  }
  const SW = 0.44, THIGH = 0.42, SHIN = 0.42;
  function legPose(ph) {            // the same walk as char_mannequin.py: hip angle (forward +) and knee bend
    if (ph < 0.5) { const u = ph / 0.5; return [SW * Math.cos(Math.PI * u), 0.10 + 0.16 * Math.sin(Math.PI * u) * (1 - u)]; }
    const u = (ph - 0.5) / 0.5; return [-SW * Math.cos(Math.PI * u), 0.10 + 1.05 * Math.pow(Math.sin(Math.PI * u), 1.3) * (1 - 0.35 * u)];
  }
  function posePrimitives(state, t) {
    const reach = (a, k) => THIGH * Math.cos(a) + SHIN * Math.cos(a - k);
    let aR = 0.02, kR = 0.04, aL = -0.02, kL = 0.04, sw = 0, lean = 0, breath = Math.sin(t * 2 * Math.PI / 3.6), sway = 0;
    if (state === 'walk') { const ph = (t / api.walk_period_s) % 1; [aR, kR] = legPose(ph); [aL, kL] = legPose((ph + 0.5) % 1); sw = 0.42 * Math.cos(2 * Math.PI * ph); lean = 0.05; breath *= 0.3; }
    else sway = Math.sin(t * 2 * Math.PI / 7.3) * 0.018;
    P.hips.position.set(sway, Math.max(reach(aR, kR), reach(aL, kL)) + 0.09, 0);     // the lower foot stands on the ground
    P.hips.rotation.set(lean, 0, -sway * 1.5);
    P.chest.position.y = 0.5 + 0.006 * breath; P.chest.scale.set(1 + 0.012 * breath, 1, 1 + 0.03 * breath); P.chest.rotation.z = sway * 2.2;
    const set = (side, a, k, q) => { side.leg.hp.rotation.x = -a; side.leg.kn.rotation.x = k; side.arm.sh.rotation.x = -q; side.arm.sh.rotation.z = (side === P.R ? -1 : 1) * 0.07; side.arm.el.rotation.x = -(0.25 + 0.35 * Math.max(0, Math.sin(q))); };
    set(P.R, aR, kR, -sw + 0.04); set(P.L, aL, kL, sw + 0.04);
  }

  let lastT = null;
  function render(heading, state, t) {
    if (!renderer) return null;
    fig.rotation.y = heading + Math.PI / 2;            // the figure's forward is +Z in three, which is -y in the world
    if (glb) {
      const next = clips[state] || clips.idle;
      if (next !== current) { next.reset().play(); if (current) current.crossFadeTo(next, 0.25, false); current = next; }
      mixer.update(lastT === null ? 0 : Math.max(0, Math.min(0.1, t - lastT)));
      if (pin) {                                       // a clip that travels is held in place: the page moves the figure
        glb.holder.position.set(0, 0, 0); fig.updateMatrixWorld(true);
        const p = fig.worldToLocal(pin.getWorldPosition(new T.Vector3()));
        if (!pin0) pin0 = p.clone();
        glb.holder.position.set(pin0.x - p.x, 0, pin0.z - p.z);
      }
    } else posePrimitives(state, t);
    lastT = t;
    renderer.render(scene, cam);
    return renderer.domElement;
  }
})();
