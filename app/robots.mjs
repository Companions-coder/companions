import eve from "../models/eve/manifest.json" with { type: "json" };

const gestures = {
  idle: { loop: true },
  walking: { loop: true },
  sitting: { loop: true },
  dance: { loop: false },
  wave: { label: "Wave", loop: false },
  curious: { label: "Curious tilt", loop: false },
  look_around: { label: "Look around", loop: false },
  nod: { label: "Nod", loop: false },
  shake: { label: "Shake head", loop: false },
  happy: { label: "Happy", loop: false },
  sleep_enter: { loop: false, next: "sleep" },
  sleep: { loop: true },
  wake: { loop: false },
};

export const robots = new Map([
  [eve.id, eve],
  ["wall-e", {
    name: "WALL·E",
    file: "wall-e.glb",
    walkAngle: 1.22,
    walkSpeed: 67.8,
    animations: {
      idle: { loop: true },
      walking: { loop: true },
      sitting: { loop: true },
      wave: { label: "Wave", loop: false },
      focus: { label: "Binocular scan", loop: false },
      tuck: { label: "Tuck and peek", loop: false },
      seedling: { label: "Plant in a boot", loop: false },
      compact: { label: "Trash cube", loop: false },
      jump: { label: "Little hop", loop: false, airborne: true },
      picked_up: { loop: true },
      land: { loop: false },
      dance: { loop: false, wide: true },
      sleep_enter: { loop: false, next: "sleep" },
      sleep: { loop: true },
      wake: { loop: false },
    },
  }],
  ["small-hero", { name: "Small Hero", file: "small-hero.glb", animations: {
    peek: { label: "Shy peek", loop: false },
    wobble: { label: "Sleepy wobble", loop: false },
    ...gestures,
  } }],
  ["bb-8", { name: "BB-8", file: "bb-8.glb", animations: {
    approval: { label: "Thumbs up", loop: false },
    scout: { label: "Scout ahead", loop: false },
    ...gestures,
    wave: { label: "Greet", loop: false },
  } }],
  ["big-hero", { name: "Big Hero", file: "big-hero.glb", animations: {
    fist_bump: { label: "Fist bump", loop: false },
    hug: { label: "Big hug", loop: false },
    ...gestures,
  } }],
]);
