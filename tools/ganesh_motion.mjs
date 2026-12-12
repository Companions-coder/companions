import { AnimationClip, Euler, MathUtils, NumberKeyframeTrack, Quaternion, QuaternionKeyframeTrack,
  Vector3, VectorKeyframeTrack } from "three";

const { sin, cos, PI } = Math;
const rad = MathUtils.degToRad;
const ease = (t, a, b) => MathUtils.smoothstep(t, a, b);
const pulse = (t, a, b, c) => ease(t, a, b) * (1 - ease(t, b, c));
const blink = (time, at) => pulse(time, at - .087, at, at + .133);
const asleep = { seat: 1, pitch: 13, tilt: 14, blink: 1, bow: 8, rest: 1 };
const vec = (x, y, z) => new Vector3(x, y, z);
const rotation = (x, y, z) => new Quaternion().setFromEuler(new Euler(rad(x), rad(y), rad(z)));
const down = vec(0, -1, 0);
const poleAxis = vec(-.045, 1, .048);

// Each two-link chain uses the original lengths. Project the bend direction
// onto the plane through the knee or elbow perpendicular to the reach.
function reach(first, second, end, target, guide, orient) {
  const a = -second.position.y, b = -end.position.y;
  const d = MathUtils.clamp(target.length(), Math.abs(a - b) + .0001, a + b - .0001);
  const line = target.normalize();
  const pole = guide.addScaledVector(line, -guide.dot(line)).normalize();
  const along = (a * a - b * b + d * d) / (2 * d);
  const joint = line.clone().multiplyScalar(along).addScaledVector(pole, Math.sqrt(Math.max(0, a * a - along * along)));
  const lower = line.multiplyScalar(d).sub(joint).normalize();
  first.quaternion.setFromUnitVectors(down, joint.normalize());
  const world = new Quaternion().setFromUnitVectors(down, lower);
  second.quaternion.copy(first.quaternion).invert().multiply(world);
  end.quaternion.copy(world).invert().multiply(orient);
}

function walk(t, a) {
  // A glance and two independent blinks over four strides. The head leads
  // the torso slightly while the trunk follows a few frames later.
  const glance = pulse(t, .32, .50, .75);
  return {
    gait: t * 4, stride: cos(a), sway: -.036 * sin(a), rise: -.021 - .031 * cos(a) ** 2,
    turn: -4 * cos(a), bow: 2, pitch: -1 + 1.5 * sin(2 * a - .8) - 5 * glance,
    tilt: 2.4 * sin(a - .4) + 4 * glance, look: 3.1 * cos(a), trunk: .27 * sin(a - .84),
    blink: blink(3.84 * t, 1.16) + blink(3.84 * t, 3.32),
    carry: 1, staffPitch: -2 + 6 * cos(a), liftStaff: .036 + .051 * Math.max(0, sin(a)) ** 2,
    swing: 12 * sin(a - .65), flutter: 4 + 9 * cos(a - .4) ** 2,
  };
}

function dance(t, a) {
  const envelope = ease(t, 0, .14) * (1 - ease(t, .83, 1));
  const beat = sin(3 * a) * envelope;
  const turn = pulse(t, .03, .19, .44) - pulse(t, .52, .72, .96);
  const flourish = pulse(t, .18, .39, .67) + .72 * pulse(t, .61, .75, .97);
  return { sway: .086 * beat, turn: 10 * turn, tilt: -10 * beat, look: -17 * turn,
    pitch: -6 * flourish + 5 * sin(6 * a) * envelope, rise: -(.035 * cos(3 * a) ** 2 + .021) * envelope,
    kick: beat, swing: 15 * beat, liftStaff: .047 * beat ** 2, arm: flourish,
    trunk: .54 * sin(3 * a - .64) * envelope, flutter: 14 * Math.abs(beat),
    blink: blink(t * 3.8, .6) + blink(t * 3.8, 2.49) };
}

const poses = {
  idle: [6, (t, a) => ({
    pitch: -1.8 - 1.6 * sin(2 * a), tilt: 3 - 5 * sin(a), look: 6 * sin(a) + 4 * pulse(t, .38, .45, .58),
    rise: -.006 + .006 * cos(2 * a), blink: blink(t * 6, 1.92) + blink(t * 6, 5.02),
    trunk: .21 * sin(a), swing: 3 * sin(a), breath: sin(a * 2),
  })],
  walking: [3.84, (t, a) => walk(t, a * 4)],
  sit_down: [1.06, t => foldLegs(t)],
  stand_up: [.98, t => foldLegs(1 - t)],
  sitting: [4.6, (t, a) => ({
    seat: 1, tilt: -4 + 3 * sin(a), pitch: 1 - 3 * cos(a), blink: blink(t * 4.6, 1.87),
    look: 8 * sin(a), rise: .006 * sin(a * 2), trunk: .17 * sin(a), breath: sin(2 * a),
  })],
  dance: [3.8, dance],
  bow: [2.55, t => {
    const dip = ease(t, .12, .43) * (1 - ease(t, .58, .94));
    const nod = ease(t, .055, .39) * (1 - ease(t, .65, .98));
    return { bow: 14 * dip, pitch: 13 * nod, rise: -.056 * dip,
      blink: ease(t, .16, .26) * (1 - ease(t, .69, .77)), heart: pulse(t, 0, .35, 1),
      trunk: -.13 * dip, flutter: 9 * dip };
  }],
  look_around: [4.35, t => {
    const scan = ease(t, .04, .22) - 2 * ease(t, .38, .60) + ease(t, .79, .98);
    const follow = ease(t, .12, .27) - 2 * ease(t, .47, .67) + ease(t, .84, 1);
    return { look: 29 * scan, pitch: -9 * pulse(t, .17, .29, .40) + 4 * pulse(t, .52, .71, .87),
      tilt: 7 * follow, turn: 7 * follow, sway: .025 * follow, trunk: .25 * follow,
      blink: blink(t * 4.35, 1.89) + blink(t * 4.35, 3.72) };
  }],
  sleep_enter: [1.85, t => {
    const nod = ease(t, .33, .96);
    return { seat: 1, pitch: 13 * nod + 8 * pulse(t, .06, .235, .39),
      tilt: 14 * nod, bow: 8 * nod, blink: .76 * pulse(t, .09, .21, .34) + ease(t, .38, .62), rest: nod };
  }],
  sleep: [4.6, (t, a) => ({ ...asleep, rise: .007 * sin(a), pitch: 13 - 2.2 * sin(a),
    tilt: 14 + 1.2 * sin(a), trunk: .06 * sin(a), breath: sin(a) })],
  wake: [1.92, t => {
    const up = 1 - ease(t, .18, .73);
    return { seat: 1, pitch: 13 * (1 - ease(t, 0, .35)) - 10 * pulse(t, .27, .58, 1),
      tilt: 14 * (1 - ease(t, 0, .4)), bow: 8 * up, rest: up,
      blink: 1 - ease(t, .08, .19) + blink(t * 2.25, .57), arm: .82 * pulse(t, .41, .73, 1) };
  }],
};

function foldLegs(t) {
  return { seat: ease(t, .03, .97), pitch: 8 * pulse(t, 0, .51, 1), bow: 5 * pulse(t, 0, .5, 1),
    tilt: -4 * t, blink: blink(t, .47), flutter: 10 * pulse(t, .1, .5, 1) };
}

function pose(rig, { seat = 0, rise = 0, sway = 0, bow = 0, turn = 0, pitch = 0, look = 0, tilt = 0,
  swing = 0, liftStaff = 0, kick = 0, gait, trunk = 0, blink = 0, stride = 0, carry = 0,
  flutter = 0, arm = 0, heart = 0, staffPitch = 0, rest = 0, breath = 0 }) {
  const { waist, body, head, staff, sash, legs, arms, deforms } = rig;
  const height = .665 + rise - .485 * seat;
  waist.position.set(sway, height, 0);
  body.rotation.set(rad(bow), rad(turn), rad(-swing * .2));
  head.rotation.set(rad(pitch), rad(look), rad(tilt));
  sash.rotation.set(rad(-72 * seat - flutter), 0, rad(swing));
  for (const { side, hip, knee, foot } of legs) {
    const step = gait == null ? 0 : (gait + (side === 1 ? .5 : 0)) % 1;
    const airborne = Math.max(0, -sin(step * 2 * PI));
    const distance = gait == null ? 0 : .219 * (step < .5 ? 1 - 4 * step : -cos((step - .5) * 2 * PI));
    const lift = Math.max(0, -side * kick) ** 2;
    // Fold one slipper across the other only after the knees have opened.
    const fold = ease(seat, .33, 1);
    const ankle = vec(-sway - side * .185 * fold + side * .087 * lift,
      .085 - height + .106 * airborne ** 2 + .127 * lift + (side > 0 ? .054 : .005) * fold,
      (.358 - side * .081) * seat + .088 * sin(PI * seat) + distance + .145 * lift);
    const angle = (side === -1 ? 62 : -21) * carry - side * (side < 0 ? 155 : 94) * fold;
    const shoe = rotation(13 * airborne * sin(4 * PI * step) - 14 * lift, angle, 5 * side * fold);
    reach(hip, knee, foot, ankle, vec(side * (.11 + 3 * seat), -.08 * seat, 1), shoe);
  }
  const [right, left] = arms;
  const handle = vec(-.566 - .041 * seat - .037 * carry, 1.095 - .091 * carry - .063 * seat + .012 * breath,
    .202 - .089 * carry - .058 * stride + .01 * breath);
  const staffQ = rotation(staffPitch, 0, 3 * carry + .8 * seat);
  const local = body.quaternion.clone().invert().multiply(staffQ);
  const handleTarget = handle.clone().sub(vec(0, .795, 0)).sub(right.shoulder.position);
  reach(right.shoulder, right.elbow, right.wrist, handleTarget, vec(-.28, -1, -.24), local);
  const handY = handle.sub(vec(0, .795, 0)).add(vec(-.064,.009,.033).applyQuaternion(local))
    .applyQuaternion(body.quaternion).y + body.position.y + height;
  staff.position.copy(poleAxis).multiplyScalar(1.14 + (liftStaff + .008 - handY) / poleAxis.clone().applyQuaternion(staffQ).y);
  const free = vec(.355 + .005 * breath, .922 + .007 * breath, .16);
  // Rest the palm against the hip. Blend orientations along the shorter
  // rotation so the hand rolls out naturally as it opens into a gesture.
  const wristRot = rotation(0, 42, -99).multiply(rotation(0, 180, 0));
  free.lerp(vec(.359, .731 + .07 * stride ** 2, .066 + .212 * stride), carry);
  wristRot.slerp(rotation(-12 - 19 * stride, -74, -8), carry);
  free.lerp(vec(.275, .836, .282), seat);
  wristRot.slerp(rotation(-31, -9, -13), seat);
  free.lerp(vec(.23, .85, .236), rest);
  wristRot.slerp(rotation(-32, -14, -61), rest);
  free.lerp(vec(.226, 1.034, .244), heart);
  wristRot.slerp(rotation(0, 16, -117).multiply(rotation(0, 180, 0)), heart);
  free.lerp(vec(.528, 1.32, .185), arm);
  wristRot.slerp(rotation(-19, 6, 155), arm);
  reach(left.shoulder, left.elbow, left.wrist, free.sub(vec(0,.795,0)).sub(left.shoulder.position),
    vec(1, -.14, -.76), wristRot);
  for (const { mesh, mode } of deforms) mesh.morphTargetInfluences[0] = mode === "Blink" ? blink : trunk;
}

export function ganeshClips(rig) {
  const { waist, body, head, sash, staff, legs, arms, deforms } = rig;
  const properties = [[waist, "position"], [body, "quaternion"], [head, "quaternion"],
    [sash, "quaternion"], [staff, "position"]];
  for (const { hip, knee, foot } of legs) {
    properties.push([hip, "quaternion"], [knee, "quaternion"], [foot, "quaternion"]);
  }
  for (const { shoulder, elbow, wrist } of arms) {
    properties.push([shoulder, "quaternion"], [elbow, "quaternion"], [wrist, "quaternion"]);
  }
  for (const { mesh } of deforms) properties.push([mesh, "morphTargetInfluences"]);
  const clips = [];
  for (const [name, [duration, sample]] of Object.entries(poses)) {
    const count = Math.round(duration * 50);
    const times = [], values = properties.map(() => []);
    for (let i = 0; i <= count; i++) {
      const t = i / count;
      pose(rig, sample(t, t * 2 * PI));
      times.push(t * duration);
      properties.forEach(([object, key], j) => {
        const value = object[key];
        values[j].push(...(Array.isArray(value) ? value : value.toArray()));
      });
    }
    const tracks = properties.map(([obj, key], i) => {
      const Track = key === "quaternion" ? QuaternionKeyframeTrack
        : key === "morphTargetInfluences" ? NumberKeyframeTrack : VectorKeyframeTrack;
      return new Track(obj.name + "." + key, times, values[i]).optimize();
    });
    clips.push(new AnimationClip(name, duration, tracks));
  }
  pose(rig, {});
  return clips;
}
