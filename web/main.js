// The permission buddy: one of three original characters modelled in Blender (blender/*.py
// -> web/models/*.glb): Chotu the naughty kid, Tinku the gadget cat, Mishmish the silent cat.
// Bro-bot, the robot built from primitives below, is the rig their parts hang on and the
// fallback if a model can't load.
// Sleeps hidden until buddy.wake() is called, then wakes up, says hi and runs
// corner to corner until buddy.sleep() is called (or it times out).
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
// All characters are bundled by esbuild as data URLs; character.js (optional, written by
// set_character.sh) picks one with window.BUDDY_CHARACTER.
import kidModelUrl from './models/naughty_kid.glb';
import gadgetCatModelUrl from './models/gadget_cat.glb';
import silentCatModelUrl from './models/silent_cat.glb';

const CHARACTERS = {
  naughty_kid: {
    model: kidModelUrl,
    name: 'CHOTU',
    bubble: 'oyeee! approve it or buy me snacks!',
    reminder: 'still waiting?? double snacks now!',
    says: 'Oyeee! Approve it... or you have to buy me snacks! Hehehe!',
    saysAgain: 'Oyeee! Still waiting? Approve it now... or it\'s double snacks! Hee hee hee!',
    allowed: 'yayyy! snacks later, okay?',
    denied: 'hmph! no snacks then...',
  },
  gadget_cat: {
    model: gadgetCatModelUrl,
    name: 'TINKU',
    bubble: 'hey buddy! approve... or I throw a gadget!',
    reminder: 'still no?? here comes the gadget!',
    says: 'Hey buddy! I will throw a gadget... if you won\'t approve!',
    saysAgain: 'Still not approved? Okay... here comes the gadget!',
    allowed: 'gadget saved for later!',
    denied: 'okay okay, gadget away...',
    throwsGadget: true,
  },
  silent_cat: {
    model: silentCatModelUrl,
    name: 'MISHMISH',
    bubble: 'MEOW?!! (approve!!)',
    reminder: '*gulp* ...meow? (approve!!)',
    says: 'Meow? ...ahh! *gulp* ...meowww! (please approve!)',
    saysAgain: '*gulp* ...meow? (still waiting!)',
    allowed: 'purrrr!',
    denied: '*sad meow*',
    meowsOnly: true,
  },
};
const activeCharacter = CHARACTERS[window.BUDDY_CHARACTER] || CHARACTERS.naughty_kid;

let viewportWidth = window.innerWidth;
let viewportHeight = window.innerHeight;
let spriteMode = false;
function computeCharacterScale() {
  return spriteMode ? Math.min(118, viewportHeight / 7.5) : Math.min(150, viewportHeight / 6);
}
let CHARACTER_SCALE_PIXELS = computeCharacterScale();
let RUN_SPEED_PIXELS_PER_SECOND = 650;
const MAX_AWAKE_SECONDS = 120;
let SCREEN_MARGIN = CHARACTER_SCALE_PIXELS * 0.9;

const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
renderer.setPixelRatio(window.devicePixelRatio);
renderer.setSize(viewportWidth, viewportHeight);
renderer.setClearColor(0x000000, 0);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(
  -viewportWidth / 2, viewportWidth / 2, viewportHeight / 2, -viewportHeight / 2, -2000, 2000
);
camera.position.z = 500;

scene.add(new THREE.AmbientLight(0xffffff, 1.1));
const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(-1, 2, 3);
scene.add(keyLight);

// ---------- build the character (unit size ~1, scaled by CHARACTER_SCALE_PIXELS) ----------
function material(colorHex) {
  return new THREE.MeshStandardMaterial({ color: colorHex, roughness: 0.45, metalness: 0.05 });
}

const character = new THREE.Group();     // positioned on screen
const facingGroup = new THREE.Group();   // rotates to face run direction
character.add(facingGroup);
const bodyGroup = new THREE.Group();     // bobs / leans while running
facingGroup.add(bodyGroup);

const body = new THREE.Mesh(new THREE.SphereGeometry(0.62, 32, 24), material(0x4f8cff));
body.scale.set(1, 1.08, 0.95);
bodyGroup.add(body);

const belly = new THREE.Mesh(new THREE.SphereGeometry(0.42, 24, 18), material(0xdbe8ff));
belly.position.set(0, -0.12, 0.38);
belly.scale.set(1, 1, 0.55);
bodyGroup.add(belly);

const eyeGroups = [];
for (const side of [-1, 1]) {
  const eye = new THREE.Group();
  eye.position.set(0.22 * side, 0.22, 0.52);
  const white = new THREE.Mesh(new THREE.SphereGeometry(0.17, 20, 16), material(0xffffff));
  const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.085, 16, 12), material(0x111111));
  pupil.position.set(0.02 * side, -0.01, 0.13);
  eye.add(white, pupil);
  bodyGroup.add(eye);
  eyeGroups.push(eye);
}

const mouthPivot = new THREE.Group();
mouthPivot.position.set(0, -0.02, 0.58);
const mouth = new THREE.Mesh(
  new THREE.TorusGeometry(0.15, 0.03, 10, 24, Math.PI),
  material(0x2a1020)
);
mouth.rotation.z = Math.PI; // smile
mouthPivot.add(mouth);
bodyGroup.add(mouthPivot);

const antennaStalk = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.35, 8), material(0x333344));
antennaStalk.position.set(0, 0.78, 0);
const antennaTip = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 12), material(0xff4d6d));
antennaTip.position.set(0, 1.0, 0);
bodyGroup.add(antennaStalk, antennaTip);

function makeLimb(lengthValue, radiusValue, colorHex) {
  const limbPivot = new THREE.Group();
  const limbMesh = new THREE.Mesh(new THREE.CapsuleGeometry(radiusValue, lengthValue, 6, 12), material(colorHex));
  limbMesh.position.y = -lengthValue / 2 - radiusValue / 2;
  limbPivot.add(limbMesh);
  return limbPivot;
}

const leftArm = makeLimb(0.4, 0.1, 0x3d74dd);
const rightArm = makeLimb(0.4, 0.1, 0x3d74dd);
leftArm.position.set(-0.64, 0.12, 0);
rightArm.position.set(0.64, 0.12, 0);
bodyGroup.add(leftArm, rightArm);

const leftLeg = makeLimb(0.3, 0.12, 0x2f5fc4);
const rightLeg = makeLimb(0.3, 0.12, 0x2f5fc4);
leftLeg.position.set(-0.26, -0.58, 0);
rightLeg.position.set(0.26, -0.58, 0);
for (const legPivot of [leftLeg, rightLeg]) {
  const foot = new THREE.Mesh(new THREE.SphereGeometry(0.16, 16, 12), material(0xffd23f));
  foot.scale.set(1, 0.6, 1.4);
  foot.position.set(0, -0.5, 0.08);
  legPivot.add(foot);
}
bodyGroup.add(leftLeg, rightLeg);

character.scale.setScalar(CHARACTER_SCALE_PIXELS);
character.visible = false;
scene.add(character);

// ---------- swap the robot's meshes for the chosen Blender character ----------
// Each GLB part is moved into the robot pivot of the same role, so the robot's run,
// wave, blink and talk animations drive it unchanged. Part origins are their joints.
const robotMeshes = [];
facingGroup.traverse((object) => { if (object.isMesh) robotMeshes.push(object); });
new GLTFLoader().load(activeCharacter.model, (gltf) => {
  const pivotsByPartName = {
    Body: bodyGroup, Eye_L: eyeGroups[0], Eye_R: eyeGroups[1], Mouth: mouthPivot,
    Arm_L: leftArm, Arm_R: rightArm, Leg_L: leftLeg, Leg_R: rightLeg,
  };
  const parts = {};
  for (const partName of Object.keys(pivotsByPartName)) {
    parts[partName] = gltf.scene.getObjectByName(partName);
    if (!parts[partName]) { console.warn('model is missing', partName, '- keeping the robot'); return; }
  }
  for (const mesh of robotMeshes) mesh.visible = false;
  for (const [partName, pivot] of Object.entries(pivotsByPartName)) {
    const part = parts[partName];
    if (pivot !== bodyGroup) pivot.position.copy(part.position); // bodyGroup's y is animated
    part.position.set(0, 0, 0);
    pivot.add(part);
  }
  facingGroup.position.y = 0.1; // lift his shoes clear of the screen edge
  bubbleHeightUnits = 1.2;      // just above the head
}, undefined, (error) => console.warn('model failed to load, keeping the robot', error));

// Optional sprite skin: if sprite.js defined window.BUDDY_SPRITE (any character) or
// window.BUDDY_SPRITES[<character name>] (just that one), show that picture
// (a flat character) instead of the 3D robot, running along the bottom of the screen.
let spriteMesh = null;
let spriteBody = null;
let spriteShadow = null;
let bubbleHeightUnits = 1.35; // just above the antenna

// Makes the white backdrop transparent by flood-filling from the image edges, so
// white inside the outlines (eyes, socks) is kept.
function removeWhiteBackground(image) {
  const canvas = document.createElement('canvas');
  canvas.width = image.width; canvas.height = image.height;
  const context = canvas.getContext('2d');
  context.drawImage(image, 0, 0);
  const imageData = context.getImageData(0, 0, canvas.width, canvas.height);
  const pixels = imageData.data;
  const isBackground = (pixelIndex) =>
    pixels[pixelIndex] > 235 && pixels[pixelIndex + 1] > 235 && pixels[pixelIndex + 2] > 235;
  const visited = new Uint8Array(canvas.width * canvas.height);
  const stack = [];
  for (let x = 0; x < canvas.width; x++) { stack.push(x, 0, x, canvas.height - 1); }
  for (let y = 0; y < canvas.height; y++) { stack.push(0, y, canvas.width - 1, y); }
  while (stack.length) {
    const y = stack.pop(), x = stack.pop();
    if (x < 0 || y < 0 || x >= canvas.width || y >= canvas.height) continue;
    const flatIndex = y * canvas.width + x;
    if (visited[flatIndex]) continue;
    visited[flatIndex] = 1;
    const pixelIndex = flatIndex * 4;
    if (pixels[pixelIndex + 3] === 0 || isBackground(pixelIndex)) {
      pixels[pixelIndex + 3] = 0;
      stack.push(x + 1, y, x - 1, y, x, y + 1, x, y - 1);
    }
  }
  context.putImageData(imageData, 0, 0);
  return canvas;
}
// A character can also have animations (animations.js, made by tools/make_animation.py from a
// video): "run" plays while running, "ask" while popping up, waving and standing by the card.
// The still picture fills in for whichever is missing.
const spriteSource = window.BUDDY_SPRITE || (window.BUDDY_SPRITES || {})[window.BUDDY_CHARACTER];
const animationSet = (window.BUDDY_ANIMATIONS || {})[window.BUDDY_CHARACTER] || {};
const SPRITE_HEIGHT_UNITS = 1.9;
const spriteClips = {};      // still | run | ask -> { mesh, texture, frames, columns, rows, fps, facing, width }
let activeClipName = null;

// The whole picture moves as one piece (cutting it into legs looked like four legs):
// it hops, squashes and stretches from the feet, leans, and casts a soft shadow.
function ensureSpriteRig() {
  if (spriteMesh) return;
  spriteMesh = new THREE.Group();
  spriteBody = new THREE.Group();          // pivot at the feet, so squash keeps him on the ground
  spriteBody.position.y = -SPRITE_HEIGHT_UNITS / 2;
  spriteShadow = new THREE.Mesh(new THREE.CircleGeometry(0.5, 32),
    new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.18, depthWrite: false }));
  spriteShadow.scale.set(1, 0.14, 1);
  spriteShadow.userData.baseWidth = 1;
  spriteShadow.position.set(0, -SPRITE_HEIGHT_UNITS / 2 + 0.02, -0.05);
  spriteMesh.add(spriteShadow, spriteBody);
  spriteMesh.position.y = 0.2;
  character.add(spriteMesh);
  bubbleHeightUnits = 1.55; // just above the head
  bubble.classList.add('small');
  facingGroup.visible = false;
  spriteMode = true;
  RUN_SPEED_PIXELS_PER_SECOND = 380;
  CHARACTER_SCALE_PIXELS = computeCharacterScale();
  SCREEN_MARGIN = CHARACTER_SCALE_PIXELS * 1.2;
  character.scale.setScalar(CHARACTER_SCALE_PIXELS);
  useBottomCornersOnly();
  layoutPanels();
}

function setClipFrame(clip, frameIndex) {
  const column = frameIndex % clip.columns;
  const row = Math.floor(frameIndex / clip.columns);
  clip.texture.offset.set(column / clip.columns, 1 - (row + 1) / clip.rows);
}

function loadClip(name, url, grid) {
  const image = new Image();
  image.onload = () => {
    const columns = grid.columns || 1, rows = grid.rows || 1;
    const texture = new THREE.CanvasTexture(removeWhiteBackground(image));
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.repeat.set(1 / columns, 1 / rows);
    texture.needsUpdate = true;
    const tileAspect = (image.width / columns) / (image.height / rows);
    const width = SPRITE_HEIGHT_UNITS * tileAspect;
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(width, SPRITE_HEIGHT_UNITS),
      new THREE.MeshBasicMaterial({ map: texture, transparent: true }));
    mesh.position.y = SPRITE_HEIGHT_UNITS / 2;
    mesh.renderOrder = 2;
    mesh.visible = false;
    ensureSpriteRig();
    spriteBody.add(mesh);
    spriteClips[name] = { mesh, texture, width, columns, rows,
      frames: grid.frames || 1, fps: grid.fps || 1, facing: grid.facing || 'left' };
    setClipFrame(spriteClips[name], 0);
  };
  image.src = url;
}

if (spriteSource) loadClip('still', spriteSource, { facing: 'left' });
for (const clipName of ['run', 'ask']) {
  if (animationSet[clipName] && animationSet[clipName].sheet) loadClip(clipName, animationSet[clipName].sheet, animationSet[clipName]);
}

// ---------- speech bubble ----------
const bubble = document.getElementById('bubble');
function showBubble(textValue) {
  bubble.textContent = textValue;
  bubble.style.opacity = '1';
}
function hideBubble() { bubble.style.opacity = '0'; }

// ---------- subtitle bar, Allow/Deny card, listening pill ----------
const subtitleElement = document.getElementById('subtitle');
const cardElement = document.getElementById('card');
const listenElement = document.getElementById('listen');
const element = (id) => document.getElementById(id);
let subtitleTimer = 0;

function postToApp(message) {
  try { window.webkit.messageHandlers.buddy.postMessage(message); } catch (error) { /* plain browser */ }
}

// The overlay lets clicks through except over these; the app asks the page where they are.
function reportClickableAreas() {
  const rects = [cardElement, listenElement]
    .filter((panel) => panel && !panel.classList.contains('hidden'))
    .map((panel) => { const r = panel.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; });
  postToApp({ type: 'rects', rects });
}
setInterval(reportClickableAreas, 500);

function layoutPanels() {
  if (!cardElement) return;
  // the card sits just left of the buddy's standing spot, above the subtitle bar
  cardElement.style.right = Math.round(SCREEN_MARGIN + CHARACTER_SCALE_PIXELS * 0.75 + 12) + 'px';
  // in picture mode the buddy runs along the bottom edge, so everything sits above him
  subtitleElement.style.bottom = '16px';
  listenElement.style.bottom = '112px';
  cardElement.style.bottom = spriteMode ? '200px' : '120px';
}

function sayInBubble(text) {
  pendingBubbleText = text;
  showBubble(text);
}

function showSubtitle(name, text, seconds) {
  element('subtitle-name').textContent = name;
  element('subtitle-text').textContent = text;
  subtitleElement.classList.remove('hidden');
  clearTimeout(subtitleTimer);
  subtitleTimer = setTimeout(() => subtitleElement.classList.add('hidden'), (seconds || 6) * 1000);
}

let cardCountdownTimer = 0;
function fillCard(request) {
  // where it comes from: the app Claude Code runs in, the folder and the git branch
  element('card-app').textContent = 'Claude Code in ' + (request.app || 'your terminal');
  element('card-branch').textContent = request.branch ? '⎇ ' + request.branch : '';
  element('card-folder').textContent = request.folder || request.project || '';
  element('card-folder').title = request.folder || '';
  element('card-show').style.display = request.appPath ? '' : 'none';
  element('card-terminal').textContent = 'answer in ' + (request.app || 'the terminal') + ' instead';
  element('card-tool').textContent = request.tool;
  element('card-title').textContent = request.title;
  element('card-detail').textContent = request.detail || '';
  element('card-detail').style.display = request.detail ? '' : 'none';
  for (const button of cardElement.querySelectorAll('button')) button.disabled = false;
  let secondsLeft = request.waitSeconds || 90;
  const tick = () => { element('card-timer').textContent = 'back to the terminal in ' + secondsLeft + 's'; };
  tick();
  clearInterval(cardCountdownTimer);
  cardCountdownTimer = setInterval(() => { secondsLeft = Math.max(0, secondsLeft - 1); tick(); }, 1000);
}

function answerCard(decision) {
  if (!requestActive) return;
  for (const button of cardElement.querySelectorAll('button')) button.disabled = true;
  postToApp({ type: 'answer', id: requestActive.id, decision });
  buddy.hideRequest(decision);   // the app confirms with the same call; it's harmless twice
}
element('card-allow').addEventListener('click', () => answerCard('allow'));
element('card-deny').addEventListener('click', () => answerCard('deny'));
function showRequestingApp() {
  if (requestActive && requestActive.appPath) postToApp({ type: 'focusApp', path: requestActive.appPath });
}
element('card-show').addEventListener('click', showRequestingApp);
element('card-terminal').addEventListener('click', () => { showRequestingApp(); answerCard('terminal'); });
element('listen-ask').addEventListener('click', () => postToApp({ type: 'ask' }));
element('listen-cancel').addEventListener('click', () => postToApp({ type: 'cancelAsk' }));

function goToStandingSpot() {
  if (state === 'running') currentCornerIndex = standCornerIndex;
  else if (state === 'standing' && !standMode) setState('running');
}

// ---------- thrown gadgets (Tinku only) ----------
// A little original gizmo: orange box, glowing button, springy antenna. Lives in the
// scene (screen pixels), not on the character, so it flies off on its own.
function makeGadget() {
  const gadget = new THREE.Group();
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.36, 0.3), material(0xff8a1f));
  const button = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 12),
    new THREE.MeshStandardMaterial({ color: 0xff3355, emissive: 0xff3355, emissiveIntensity: 0.6 }));
  button.position.set(0.1, 0.05, 0.16);
  const screen = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.12, 0.02),
    new THREE.MeshStandardMaterial({ color: 0x38e8ff, emissive: 0x38e8ff, emissiveIntensity: 0.8 }));
  screen.position.set(-0.11, 0.06, 0.16);
  const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 8), material(0x555c66));
  antenna.position.set(0.16, 0.32, 0);
  const tip = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 10), material(0xffe14d));
  tip.position.set(0.16, 0.48, 0);
  gadget.add(box, button, screen, antenna, tip);
  gadget.visible = false;
  gadget.userData = { velocity: new THREE.Vector3(), spin: 0, age: 0 };
  scene.add(gadget);
  return gadget;
}
const gadgetPool = activeCharacter.throwsGadget ? [makeGadget(), makeGadget(), makeGadget()] : [];
const handWorldPosition = new THREE.Vector3();

function throwGadget() {
  const gadget = gadgetPool.find(g => !g.visible) || gadgetPool[0];
  if (!gadget) return;
  rightArm.getWorldPosition(handWorldPosition);
  gadget.position.set(handWorldPosition.x, handWorldPosition.y + CHARACTER_SCALE_PIXELS * 0.3, 50);
  gadget.scale.setScalar(CHARACTER_SCALE_PIXELS * 0.55);
  gadget.rotation.set(0, 0, 0);
  const towardCentre = character.position.x > 0 ? -1 : 1;
  const atTop = character.position.y > 0;
  gadget.userData.velocity.set(towardCentre * (420 + Math.random() * 160), atTop ? 120 : 520, 0);
  gadget.userData.spin = towardCentre * -(9 + Math.random() * 4);
  gadget.userData.age = 0;
  gadget.visible = true;
}

function updateGadgets(deltaSeconds) {
  for (const gadget of gadgetPool) {
    if (!gadget.visible) continue;
    const data = gadget.userData;
    data.age += deltaSeconds;
    data.velocity.y -= 1100 * deltaSeconds;
    gadget.position.addScaledVector(data.velocity, deltaSeconds);
    gadget.rotation.z += data.spin * deltaSeconds;
    gadget.rotation.x += data.spin * 0.4 * deltaSeconds;
    const shrink = data.age > 1.0 ? Math.max(0, 1 - (data.age - 1.0) / 0.4) : 1;
    gadget.scale.setScalar(CHARACTER_SCALE_PIXELS * 0.55 * shrink);
    if (shrink <= 0 || gadget.position.y < -viewportHeight / 2 - 200) gadget.visible = false;
  }
}

// ---------- state machine ----------
let bottomCornersOnly = false;
let cornerSequence = [];
let standCornerIndex = 0;
let standMode = false;      // true while the card is up or the buddy is answering
let requestActive = null;   // the request shown on the card
let askActive = false;
function nextCornerAfter(cornerIndex) {
  return standMode ? standCornerIndex : (cornerIndex + 1) % cornerSequence.length;
}
function buildCornerSequence() {
  const bottomLeft  = { x: -viewportWidth / 2 + SCREEN_MARGIN, y: -viewportHeight / 2 + SCREEN_MARGIN * 1.1 };
  const topRight    = { x:  viewportWidth / 2 - SCREEN_MARGIN, y:  viewportHeight / 2 - SCREEN_MARGIN * 1.6 };
  const bottomRight = { x:  viewportWidth / 2 - SCREEN_MARGIN, y: -viewportHeight / 2 + SCREEN_MARGIN * 1.1 };
  const topLeft     = { x: -viewportWidth / 2 + SCREEN_MARGIN, y:  viewportHeight / 2 - SCREEN_MARGIN * 1.6 };
  cornerSequence = bottomCornersOnly ? [bottomLeft, bottomRight] : [bottomLeft, topRight, bottomRight, topLeft];
  standCornerIndex = cornerSequence.indexOf(bottomRight);
  layoutPanels();
}
buildCornerSequence();

// The overlay window can move to another display (the one your cursor is on).
window.addEventListener('resize', () => {
  viewportWidth = window.innerWidth;
  viewportHeight = window.innerHeight;
  CHARACTER_SCALE_PIXELS = computeCharacterScale();
  SCREEN_MARGIN = CHARACTER_SCALE_PIXELS * (spriteMode ? 1.2 : 0.9);
  renderer.setSize(viewportWidth, viewportHeight);
  camera.left = -viewportWidth / 2; camera.right = viewportWidth / 2;
  camera.top = viewportHeight / 2; camera.bottom = -viewportHeight / 2;
  camera.updateProjectionMatrix();
  character.scale.setScalar(CHARACTER_SCALE_PIXELS);
  buildCornerSequence();
  if (state !== 'hidden') { currentCornerIndex = 0; placeAtCorner(0); }
});

function useBottomCornersOnly() {
  bottomCornersOnly = true; // bottom-left <-> bottom-right
  buildCornerSequence();
}

let state = 'hidden';          // hidden | waking | running | waving | sleeping
let stateElapsedSeconds = 0;
let awakeElapsedSeconds = 0;
let currentCornerIndex = 0;
let runPhase = 0;
let speakingUntilSeconds = 0;
let clockSeconds = 0;
let pendingBubbleText = activeCharacter.bubble;
let lastDirectionX = 1;

let waveThrewGadget = false;
function setState(newState) { state = newState; stateElapsedSeconds = 0; waveThrewGadget = false; }

function placeAtCorner(cornerIndex) {
  character.position.set(cornerSequence[cornerIndex].x, cornerSequence[cornerIndex].y, 0);
}

function notifyNative(messageName) {
  try { window.webkit.messageHandlers.buddy.postMessage(messageName); } catch (error) { /* running in a plain browser */ }
}

function wakeUp(bubbleText) {
  awakeElapsedSeconds = 0;
  if (state === 'hidden' || state === 'sleeping') {
    notifyNative('awake');
    currentCornerIndex = 0;
    placeAtCorner(0);
    character.visible = true;
    character.scale.setScalar(CHARACTER_SCALE_PIXELS * 0.2);
    pendingBubbleText = bubbleText;
    setState('waking');
    return true;
  }
  return false;
}

const buddy = {
  wake(messageText) {
    if (wakeUp(activeCharacter.bubble)) {
      showSubtitle(activeCharacter.name, activeCharacter.says, 6);
    } else {
      pendingBubbleText = messageText || activeCharacter.reminder;
      if (!requestActive) showBubble(pendingBubbleText);
      showSubtitle(activeCharacter.name, activeCharacter.saysAgain, 6);
    }
    speakingUntilSeconds = clockSeconds + 2.2;
  },
  sleep(force) {
    if (state === 'hidden') return true;
    if ((requestActive || askActive) && !force) return true;   // another session's "clear" mustn't hide the card
    hideBubble();
    standMode = false;
    setState('sleeping');
    return true;
  },
  // Allow/Deny card for a PermissionRequest (see hook/permission-request.py)
  showRequest(request) {
    requestActive = request;
    standMode = true;
    fillCard(request);
    if (!wakeUp(activeCharacter.bubble)) goToStandingSpot();
    hideBubble();
    cardElement.classList.remove('hidden');
    showSubtitle(activeCharacter.name, activeCharacter.says, 6);
    speakingUntilSeconds = clockSeconds + 2.5;
    awakeElapsedSeconds = 0;
    setTimeout(reportClickableAreas, 50);
    return true;
  },
  hideRequest(decision) {
    if (!requestActive) return true;
    requestActive = null;
    clearInterval(cardCountdownTimer);
    cardElement.classList.add('hidden');
    reportClickableAreas();
    standMode = askActive;
    const reaction = decision === 'allow' ? activeCharacter.allowed
      : decision === 'deny' ? activeCharacter.denied : 'okay, answer me in the terminal!';
    sayInBubble(reaction);
    speakingUntilSeconds = clockSeconds + 1.5;
    if (decision === 'allow' || decision === 'deny') {
      setTimeout(() => { if (!requestActive && !askActive) buddy.sleep(); }, 2200);
    }
    return true;
  },
  subtitle(name, text, seconds) { showSubtitle(name, text, seconds); return true; },
  // push-to-talk (the app does the listening and asking)
  startAsk() {
    askActive = true;
    standMode = true;
    awakeElapsedSeconds = 0;
    if (!wakeUp('hmm? ask me!')) { goToStandingSpot(); if (!requestActive) sayInBubble('hmm? ask me!'); }
    return true;
  },
  listening(text) {
    if (text === null) {
      listenElement.classList.add('hidden');
    } else {
      element('listen-text').textContent = text || 'Listening… ask me anything';
      listenElement.classList.remove('hidden');
    }
    setTimeout(reportClickableAreas, 50);
    return true;
  },
  thinking(isThinking) {
    if (isThinking && !requestActive) sayInBubble('hmm... thinking...');
    return true;
  },
  answer(text) {
    awakeElapsedSeconds = 0;
    const words = text.split(/\s+/).length;
    const shown = activeCharacter.meowsOnly ? 'MEOW! (' + text + ')' : text;
    showSubtitle(activeCharacter.name, shown, Math.max(5, words * 0.42 + 2));
    if (!requestActive) sayInBubble(activeCharacter.meowsOnly ? 'meow meow!' : (text.length > 42 ? text.slice(0, 40) + '…' : text));
    speakingUntilSeconds = clockSeconds + Math.max(2, words * 0.36);
    return true;
  },
  endAsk(delaySeconds) {
    setTimeout(() => {
      askActive = false;
      standMode = !!requestActive;
      if (!requestActive) buddy.sleep(true);
    }, (delaySeconds || 0) * 1000);
    return true;
  },
  state() { return state; },
};
window.buddy = buddy;

function animateLimbsIdle(timeSeconds) {
  leftArm.rotation.set(0, 0, 0.15 + Math.sin(timeSeconds * 2) * 0.05);
  rightArm.rotation.set(0, 0, -0.15 - Math.sin(timeSeconds * 2) * 0.05);
  leftLeg.rotation.x = 0;
  rightLeg.rotation.x = 0;
}

function animateRun(deltaSeconds) {
  runPhase += deltaSeconds * 16;
  const swing = Math.sin(runPhase);
  leftLeg.rotation.x = swing * 1.0;
  rightLeg.rotation.x = -swing * 1.0;
  leftArm.rotation.set(-swing * 1.1, 0, 0.5);
  rightArm.rotation.set(swing * 1.1, 0, -0.5);
  bodyGroup.position.y = Math.abs(swing) * 0.14;
  bodyGroup.rotation.x = 0.18;
  bodyGroup.rotation.z = Math.sin(runPhase * 0.5) * 0.06;
}

function updateEyes(timeSeconds, openness) {
  const blink = (timeSeconds % 3.2) > 3.1 ? 0.1 : 1;
  for (const eye of eyeGroups) eye.scale.y = Math.max(0.08, openness * blink);
}

function updateMouth(timeSeconds) {
  if (clockSeconds < speakingUntilSeconds) {
    mouthPivot.scale.set(1.1, 0.5 + Math.abs(Math.sin(timeSeconds * 14)) * 1.4, 1);
  } else {
    mouthPivot.scale.set(1, 1, 1);
  }
}

function updateBubblePosition() {
  const screenX = character.position.x + viewportWidth / 2;
  const screenY = viewportHeight / 2 - character.position.y;
  // Keep the whole bubble on screen (it is centred on `left` and sits above `top`).
  const halfWidth = bubble.offsetWidth / 2 + 8;
  const clampedX = Math.min(Math.max(screenX, halfWidth), viewportWidth - halfWidth);
  const clampedY = Math.max(screenY - CHARACTER_SCALE_PIXELS * bubbleHeightUnits - 12, bubble.offsetHeight + 8);
  bubble.style.left = clampedX + 'px';
  bubble.style.top = clampedY + 'px';
}

function animateSprite(deltaSeconds) {
  // pick the clip for what he's doing
  // your clips win over the still picture in every state
  const preference = state === 'running' ? ['run', 'ask', 'still'] : ['ask', 'run', 'still'];
  const clipName = preference.find((name) => spriteClips[name]);
  if (!clipName) return;
  const clip = spriteClips[clipName];
  if (clipName !== activeClipName) {
    for (const [name, other] of Object.entries(spriteClips)) other.mesh.visible = name === clipName;
    activeClipName = clipName;
    spriteShadow.userData.baseWidth = clip.width * 0.8;
  }
  const animated = clip.frames > 1;
  if (animated) setClipFrame(clip, Math.floor(clockSeconds * clip.fps) % clip.frames);

  // which way it faces: a still picture faces left, a run clip says which way it was drawn
  const goingRight = lastDirectionX >= 0;
  const facingSign = clip.facing === 'front' ? 1 : clip.facing === 'right' ? (goingRight ? 1 : -1) : (goingRight ? -1 : 1);

  let hop = 0, lean = 0, stretch = 1;
  if (animated) {
    // the drawing already moves; add only a light bounce while running
    if (state === 'running') { hop = Math.abs(Math.sin(runPhase * 0.5)) * 0.06; lean = 0.04; }
    else if (state === 'waking') { const pop = Math.min(stateElapsedSeconds / 0.5, 1); stretch = 0.6 + 0.4 * pop; }
  } else if (state === 'running') {
    // a bouncy run: up on the stride, squashed on landing, leaning into the run
    const stride = Math.sin(runPhase * 0.5);
    hop = Math.abs(stride) * 0.22;
    stretch = 1 + (Math.abs(stride) - 0.35) * 0.12;
    lean = 0.1 + Math.sin(runPhase) * 0.03;
  } else if (state === 'waving') {
    // excited little jumps on the spot
    const jump = Math.abs(Math.sin(clockSeconds * 8));
    hop = jump * 0.28;
    stretch = 1 + (jump - 0.4) * 0.14;
    lean = Math.sin(clockSeconds * 8) * 0.06;
  } else if (state === 'waking') {
    const pop = Math.min(stateElapsedSeconds / 0.5, 1);
    stretch = 0.6 + 0.4 * pop + Math.sin(pop * Math.PI) * 0.15;
    lean = Math.sin(clockSeconds * 10) * 0.08;
  } else {
    // standing by the card: breathing and a slow sway
    stretch = 1 + Math.sin(clockSeconds * 2.4) * 0.025;
    lean = Math.sin(clockSeconds * 1.3) * 0.03;
  }
  if (!animated && clockSeconds < speakingUntilSeconds) stretch += Math.abs(Math.sin(clockSeconds * 18)) * 0.03; // talking
  spriteMesh.position.y = 0.2;
  spriteMesh.scale.set(facingSign, 1, 1);
  spriteBody.position.y = -SPRITE_HEIGHT_UNITS / 2 + hop;   // feet stay on the ground line
  spriteBody.rotation.z = lean * (clip.facing === 'right' ? -1 : 1);
  spriteBody.scale.set(1 / Math.sqrt(stretch), stretch, 1);
  spriteShadow.scale.x = spriteShadow.userData.baseWidth * (1 - hop * 0.9);
  spriteShadow.material.opacity = 0.18 * (1 - hop * 1.5);
}

const clock = new THREE.Clock();
function frame() {
  requestAnimationFrame(frame);
  const deltaSeconds = Math.min(clock.getDelta(), 0.05);
  clockSeconds += deltaSeconds;
  stateElapsedSeconds += deltaSeconds;

  if (state !== 'hidden') {
    awakeElapsedSeconds += deltaSeconds;
    if (awakeElapsedSeconds > MAX_AWAKE_SECONDS && state !== 'sleeping') buddy.sleep();
  }

  if (state === 'waking') {
    // pop up, stretch both arms overhead, open eyes
    const progress = Math.min(stateElapsedSeconds / 1.1, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    character.scale.setScalar(CHARACTER_SCALE_PIXELS * (0.2 + 0.8 * eased));
    leftArm.rotation.set(0, 0, -Math.PI * 0.85 * eased);
    rightArm.rotation.set(0, 0, Math.PI * 0.85 * eased);
    leftLeg.rotation.x = 0; rightLeg.rotation.x = 0;
    bodyGroup.position.y = Math.sin(progress * Math.PI) * 0.2;
    bodyGroup.rotation.set(0, 0, 0);
    facingGroup.rotation.y = Math.sin(clockSeconds * 8) * 0.3;
    updateEyes(clockSeconds, 0.1 + 0.9 * eased);
    if (stateElapsedSeconds > 0.4 && !requestActive) showBubble(pendingBubbleText);
    if (progress >= 1 && stateElapsedSeconds > 1.8) {
      currentCornerIndex = standMode ? standCornerIndex : 1;
      setState('running');
    }
  } else if (state === 'running') {
    const target = cornerSequence[currentCornerIndex];
    const deltaX = target.x - character.position.x;
    const deltaY = target.y - character.position.y;
    const distance = Math.hypot(deltaX, deltaY);
    const step = RUN_SPEED_PIXELS_PER_SECOND * deltaSeconds;
    if (distance <= step) {
      character.position.x = target.x;
      character.position.y = target.y;
      setState('waving');
    } else {
      character.position.x += (deltaX / distance) * step;
      character.position.y += (deltaY / distance) * step;
      lastDirectionX = deltaX >= 0 ? 1 : -1;
      animateRun(deltaSeconds);
    }
    const targetYaw = lastDirectionX * 0.9;
    facingGroup.rotation.y += (targetYaw - facingGroup.rotation.y) * Math.min(1, deltaSeconds * 12);
    updateEyes(clockSeconds, 1);
  } else if (state === 'waving') {
    // arrive, face the viewer, wave and shout
    facingGroup.rotation.y += (0 - facingGroup.rotation.y) * Math.min(1, deltaSeconds * 10);
    bodyGroup.rotation.set(0, 0, 0);
    bodyGroup.position.y = Math.abs(Math.sin(clockSeconds * 6)) * 0.08;
    leftLeg.rotation.x = 0; rightLeg.rotation.x = 0;
    leftArm.rotation.set(0, 0, -0.15);
    if (activeCharacter.throwsGadget) {
      // wind up overhead, then fling a gadget toward the middle of the screen
      const windUp = Math.min(stateElapsedSeconds / 0.35, 1);
      if (stateElapsedSeconds < 0.35) {
        rightArm.rotation.set(0, 0, Math.PI * (0.5 + 0.45 * windUp));
      } else {
        if (!waveThrewGadget) { throwGadget(); waveThrewGadget = true; }
        const follow = Math.min((stateElapsedSeconds - 0.35) / 0.25, 1);
        rightArm.rotation.set(0, 0, Math.PI * (0.95 - 0.7 * follow));
      }
    } else {
      // wave up and outward, so the hand stays clear of the head
      rightArm.rotation.set(0, 0, Math.PI * 0.75 + Math.sin(clockSeconds * 14) * 0.35);
    }
    updateEyes(clockSeconds, 1);
    if (stateElapsedSeconds > (activeCharacter.throwsGadget ? 1.1 : 0.9)) {
      if (standMode && currentCornerIndex === standCornerIndex) {
        setState('standing');
      } else {
        currentCornerIndex = nextCornerAfter(currentCornerIndex);
        setState('running');
      }
    }
  } else if (state === 'standing') {
    // by the card: face you, breathe, and wave (or throw) every few seconds
    facingGroup.rotation.y += (0 - facingGroup.rotation.y) * Math.min(1, deltaSeconds * 10);
    bodyGroup.rotation.set(0, 0, 0);
    bodyGroup.position.y = Math.abs(Math.sin(clockSeconds * 3)) * 0.03;
    animateLimbsIdle(clockSeconds);
    updateEyes(clockSeconds, 1);
    if (!standMode) {
      currentCornerIndex = nextCornerAfter(currentCornerIndex);
      setState('running');
    } else if (stateElapsedSeconds > 5) {
      setState('waving');
    }
  } else if (state === 'sleeping') {
    // shrink down, eyes close, then hide
    const progress = Math.min(stateElapsedSeconds / 0.9, 1);
    character.scale.setScalar(CHARACTER_SCALE_PIXELS * (1 - 0.8 * progress));
    animateLimbsIdle(clockSeconds);
    updateEyes(clockSeconds, 1 - progress);
    if (progress >= 1) {
      character.visible = false;
      setState('hidden');
      notifyNative('asleep');
    }
  }

  updateGadgets(deltaSeconds);
  if (spriteMesh) animateSprite(deltaSeconds);
  updateMouth(clockSeconds);
  antennaTip.scale.setScalar(1 + Math.sin(clockSeconds * 6) * 0.15);
  if (character.visible) updateBubblePosition();
  renderer.render(scene, camera);
}
frame();
