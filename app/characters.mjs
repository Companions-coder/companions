import { robots } from "./robots.mjs";

// Standalone animated GLBs share the same renderer and action menu.
export const characters = new Map([
  ...robots,
  ["baby-groot", {
    name: "Baby Groot",
    file: "baby-groot.glb",
    // The stance foot travels .332 world units over 11 frames at 24 fps.
    walkSpeed: .332 * 24 / 11 * 172 / 2.2,
    walkAngle: 1.30,
    animations: {
      idle: { loop: true },
      walking: { loop: true },
      sit_down: { loop: false, transition: true, seated: true },
      stand_up: { loop: false, transition: true },
      sitting: { loop: true, seated: true },
      dance: { loop: false },
      wave: { label: "Wave", loop: false },
      curious: { label: "Curious tilt", loop: false },
      gift: { label: "Offer a flower", loop: false },
      freeze_dance: { label: "Caught dancing", loop: false },
      leaf_dance: { label: "Leaf dance", loop: false },
      curtsy: { label: "Shy curtsy", loop: false },
      serenade: { label: "Leaf serenade", loop: false },
      hug: { label: "Little hug", loop: false },
      tantrum: { label: "Tiny tantrum", loop: false, floor: true },
      lounge: { label: "Chin in hand", loop: false, floor: true },
      sleep_enter: { loop: false, next: "sleep", floor: true },
      sleep: { loop: true, floor: true },
      wake: { loop: false, floor: true },
    },
  }],
  ["bal-ganesh", {
    name: "Bal Ganesh",
    file: "bal-ganesh.glb",
    walkSpeed: 49.8,
    walkAngle: .935,
    animations: {
      idle: { loop: true },
      walking: { loop: true },
      sit_down: { loop: false, transition: true, seated: true },
      stand_up: { loop: false, transition: true },
      sitting: { loop: true, seated: true },
      dance: { loop: false },
      bow: { label: "Bow", loop: false },
      look_around: { label: "Look around", loop: false },
      sleep_enter: { loop: false, next: "sleep", seated: true },
      sleep: { loop: true, seated: true },
      wake: { loop: false, seated: true },
    },
  }],
]);
