import * as T from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

const smooth = T.MathUtils.smoothstep;
const gauss = (x, r) => Math.exp(-((x / r) ** 2));

// Construct a continuous ring surface through the cross-sections of a limb.
function surface(profile, slices, rings, shape) {
  const curve = new T.CatmullRomCurve3(profile.map(([y, rx, rz = rx]) => new T.Vector3(y, rx, rz)));
  const points = [], faces = [];
  for (let i = 0; i <= rings; i++) {
    const { x: y, y: rx, z: rz } = curve.getPoint(i / rings);
    for (let j = 0; j < slices; j++) {
      const a = j * Math.PI * 2 / slices;
      points.push(...shape(rx * Math.cos(a), y, rz * Math.sin(a)));
      if (i === rings) continue;
      const p = i * slices + j, q = i * slices + (j + 1) % slices;
      faces.push(p, p + slices, q, q, p + slices, q + slices);
    }
  }
  for (let i = 1; i < slices - 1; i++) {
    const top = rings * slices;
    faces.push(0, i, i + 1, top, top + i + 1, top + i);
  }
  const geo = new T.BufferGeometry();
  geo.setIndex(faces);
  geo.setAttribute("position", new T.Float32BufferAttribute(points, 3));
  geo.computeVertexNormals();
  return geo;
}

function oval(x, y, z, a, b, c, rot = 0) {
  return new T.SphereGeometry(1, 18, 12).scale(a, b, c).rotateZ(rot).translate(x, y, z);
}
function hoop(r, t, y) {
  return new T.TorusGeometry(r, t, 10, 56).rotateX(Math.PI / 2).translate(0, y, 0);
}

function hand(wrist, skin) {
  const parts = [oval(.006, -.042, 0, .063, .078, .043)];
  for (let i = 0; i < 4; i++) {
    const x = (i - 1.5) * .029;
    const length = [.048, .068, .076, .068][i];
    const line = new T.CatmullRomCurve3([
      new T.Vector3(x, -.071, .002), new T.Vector3(x * 1.09, -.088 - length * .35, .008),
      new T.Vector3(x * 1.07, -.078 - length, .016), new T.Vector3(x, -.089 - length, .029),
    ]);
    parts.push(new T.TubeGeometry(line, 12, .016 - .00075 * i, 10));
    parts.push(oval(x, -.089 - length, .029, .015, .015, .015));
  }
  parts.push(oval(.053, -.058, .03, .023, .051, .024, .36),
    oval(.071, -.092, .046, .019, .028, .023, -.01));
  add(wrist, "Fingers", mergeGeometries(parts), skin);
}

function add(parent, name, geo, mat) {
  const mesh = new T.Mesh(geo, mat);
  mesh.name = name;
  parent.add(mesh);
  return mesh;
}

function bands(bone, y, radius, name, mats, stud) {
  const rings = [hoop(radius, .009, y), hoop(radius, .004, y + .011), hoop(radius, .004, y - .011)];
  for (let j = 0; j < 18; j++) {
    const angle = Math.PI * 2 * j / 18;
    rings.push(oval(radius * Math.cos(angle), y, radius * Math.sin(angle), .010, .009, .010));
  }
  rings.push(oval(0, y, radius, .033, .031, .014));
  add(bone, name, mergeGeometries(rings), mats.gold);
  add(bone, name + "Stone", oval(0, y, radius + .011, .022, .021, .011), stud);
}

function brocade(waist, mats) {
  // A beaded border follows the drape and lifts at the red sash knot.
  const line = [], beads = [];
  for (let j = 0; j < 96; j++) {
    const a = 2 * Math.PI * j / 96;
    const u = Math.cos(a), v = Math.sin(a);
    const front = Math.max(0, v), back = Math.max(0, -v);
    const lo = .579 + .128 * gauss(u + .104, .325) * front ** 3 + .021 * back +
      .022 * back ** 6 + .010 * u;
    const y = lo + .133 * (.788 + .05 * u + .005 * Math.cos(2 * a) - lo);
    const x = -.018 + .319 * u, z = -.018 + .273 * v;
    line.push(new T.Vector3(x, y - .665, z));
    if (j % 2 === 0) beads.push(new T.SphereGeometry(.0068, 8, 5).translate(x, y - .665, z));
  }
  beads.push(new T.TubeGeometry(new T.CatmullRomCurve3(line, true), 160, .0038, 7, true));
  add(waist, "BrocadeBeads", mergeGeometries(beads), mats.gold);
  // Raised lotus clasp and gemstone follow the waist as the knees bend.
  const petals = [];
  for (let i = 0; i < 12; i++) {
    const a = i * Math.PI / 6;
    petals.push(oval(-.062 + .038 * Math.cos(a), .11 + .038 * Math.sin(a), .299,
      .016, .008, .008, a));
  }
  petals.push(new T.TorusGeometry(.027, .006, 8, 44).translate(-.062, .11, .307));
  add(waist, "LotusClasp", mergeGeometries(petals), mats.gold);
  add(waist, "LotusCabochon", oval(-.062, .11, .308, .023, .023, .013), mats.jade);
}

// Fit jewelry to the actual horizontal cross sections of the torso. Bind it
// to the same waist and chest weights so a bow cannot leave the chain behind.
function necklace(root, torso, waist, body, mats, segments) {
  const p = torso.attributes.position;
  function depth(x, y, back = false) {
    let row = 0;
    while (row + 2 < p.count / segments && p.getY((row + 1) * segments) < y) row++;
    function at(i) {
      const start = i * segments;
      let a = start;
      while (a < start + segments / 2 - 1 && p.getX(a + 1) > x) a++;
      const f = T.MathUtils.clamp((x - p.getX(a)) / (p.getX(a + 1) - p.getX(a)), 0, 1);
      const z = j => p.getZ(back ? start + (segments - (j - start)) % segments : j);
      return T.MathUtils.lerp(z(a), z(a + 1), f);
    }
    const h = p.getY(row * segments);
    return T.MathUtils.lerp(at(row), at(row + 1), (y - h) / (p.getY((row + 1) * segments) - h));
  }
  const centre = y => -.022 + .039 * smooth(y, .84, 1.26);
  const front = (x, y, lift = 0) => new T.Vector3(x, y, depth(x, y) + lift);
  const gold = [], jade = [], ruby = [], sapphire = [];
  const tube = (points, r, n, loop = false) =>
    new T.TubeGeometry(new T.CatmullRomCurve3(points, loop), n, r, 8, loop);
  const circle = (c, r, w) => new T.TorusGeometry(r, w, 10, 40).translate(c.x, c.y, c.z);
  const place = (group, name, mat) => bind(root, name, group, mat, [waist, body], torsoWeights);
  const tau = Math.PI * 2;
  // Lay the sacred thread over the left shoulder and the opposite hip.
  // Follow the chest and back separately, with a free arc over the fabric.
  const thread = [new T.Vector3(.169, 1.226, -.037)];
  for (let i = 0; i <= 24; i++) {
    const t = i / 24;
    const h = 1.212 - .377 * t;
    const x = .173 - .115 * t ** 1.95;
    thread.push(front(x, h, .005));
  }
  for (const point of [[.032,.795,.274],[.013,.735,.289],[-.065,.623,.316],
    [-.171,.546,.262],[-.265,.544,.186],[-.339,.594,.060],[-.342,.648,-.09],
    [-.281,.712,-.19],[-.206,.778,-.238],[-.162,.824,-.219]]) {
    thread.push(new T.Vector3(...point));
  }
  for (let i = 0; i <= 24; i++) {
    const t = i / 24;
    const h = .86 + .352 * t;
    const x = -.129 + .299 * t;
    thread.push(new T.Vector3(x, h, depth(x,h,true) - .005));
  }
  place([tube(thread, .00155, 230, true)], "Yajnopavita", mats.thread);

  // A tight jewelled kantha, continuous behind the neck and lower in front.
  const collar = t => {
    const c = Math.cos(t), s = Math.sin(t);
    const y = 1.256 - .084 * Math.max(0, c) ** 2;
    const x = centre(y) + .140 * s;
    return new T.Vector3(x, y, Math.max(-.037 + .121 * c, c > 0 ? depth(x, y) + .009 : -1));
  };
  gold.push(tube(Array.from({length: 96}, (_, i) => collar(i / 96 * tau)), .014, 128, true));
  for (let i = -6; i <= 6; i++) {
    const c = collar(i * .198);
    const mat = [ruby, jade, sapphire][Math.abs(i) % 3];
    gold.push(oval(c.x, c.y, c.z + .006, .016, .016, .009));
    mat.push(oval(c.x, c.y, c.z + .014, .010, .011, .007));
  }

  // Two matching paisley strands. Keep the small links and the pendant
  // independently visible on either side of the curved trunk.
  const path = new T.CatmullRomCurve3([[.129, 1.235], [.152, 1.182], [.144, 1.129],
    [.123, 1.072], [.093, 1.014], [.053, .965], [0, .949]].map(([x,y]) => new T.Vector3(x,y,0)));
  for (const side of [-1, 1]) {
    const strand = (t, lift = .012) => {
      const v = path.getPointAt(t);
      return front(centre(v.y) + side*v.x, v.y, lift);
    };
    gold.push(tube(Array.from({length: 49}, (_, i) => strand(i/48)), .0052, 64));
    for (let k = 0; k < 26; k++) {
      const c = strand((k+.5)/26, .013);
      gold.push(new T.SphereGeometry(.0071, 10, 7).translate(c.x, c.y, c.z));
    }
    for (const [t, scale] of [[.18,.60],[.33,.75],[.49,.88],[.655,1],[.834,.7]]) {
      const center = strand(t);
      const tangent = path.getTangentAt(t);
      const local = (u,v,h) => {
        const x = center.x + side*scale*(-tangent.y*u - tangent.x*v);
        const y = center.y + scale*(tangent.x*u - tangent.y*v);
        return front(x,y,h);
      };
      const curl = [[0,.035],[.015,.013],[.017,-.009],[.003,-.023],
        [-.017,-.021],[-.026,-.011],[-.022,-.002],[-.014,-.005]];
      gold.push(tube(curl.map(([u,v]) => local(u,v,.018)),.005*scale,22));
      const c = local(.007,-.005,.015);
      gold.push(oval(c.x,c.y,c.z,.014*scale,.025*scale,.007,-side*Math.asin(tangent.x)));
      const bud = local(-.014,-.005,.018);
      gold.push(oval(bud.x,bud.y,bud.z,.008*scale,.008*scale,.008*scale));
    }
  }
  const y = .915, x = centre(y);
  const pendant = front(x, y, .018);
  gold.push(oval(x,y,pendant.z,.040,.041,.014));
  gold.push(circle(pendant.clone().add(new T.Vector3(0,0,.012)),.028,.0055));
  for (let i = 0; i < 18; i++) {
    const a = i*tau/18;
    const c = front(x+.038*Math.cos(a),y+.038*Math.sin(a),.020);
    gold.push(new T.SphereGeometry(.0064, 10, 7).translate(c.x, c.y, c.z));
  }
  const drop = front(x, y-.051, .021);
  gold.push(oval(x, drop.y, drop.z, .009,.014,.008));
  place(gold,"Haar",mats.gold);
  place(jade,"CollarEmerald",mats.jade);
  place(ruby,"CollarRuby",mats.ruby);
  const blue = mats.jade.clone();
  blue.name = "Peacock blue";
  blue.color.set("#0d559d");
  place(sapphire,"CollarSapphire",blue);
  place([oval(x,y,pendant.z+.014,.023,.024,.016)],"HaarPendant",mats.ruby);
}

const torsoWeights = y => [0, smooth(y, .785, 1.02)];

// Mesh vertices stay in model space. Each transition blends two adjacent
// bones, with the rigid shoes, bracelets and hands mounted on the same chain.
function bind(root, name, parts, mat, bones, weights) {
  const geo = mergeGeometries(parts);
  const points = geo.attributes.position;
  const ids = [], amounts = [];
  for (let i = 0; i < points.count; i++) {
    const [j, w] = weights(points.getY(i));
    ids.push(j, j + 1, 0, 0);
    amounts.push(1 - w, w, 0, 0);
  }
  geo.setAttribute("skinIndex", new T.Uint16BufferAttribute(ids, 4));
  geo.setAttribute("skinWeight", new T.Float32BufferAttribute(amounts, 4));
  const mesh = new T.SkinnedMesh(geo, mat);
  mesh.name = name;
  mesh.frustumCulled = false;
  root.add(mesh);
  mesh.bind(new T.Skeleton(bones));
  return mesh;
}

export function dressRig({ root, waist, body, legs, arms, trousers, mats }) {
  const torso = surface([
    [.683,.179,.150],[.760,.278,.227],[.853,.283,.235],[.924,.268,.215],
    [1.006,.243,.194],[1.093,.245,.175],[1.162,.231,.159],[1.206,.191,.142],
    [1.242,.132,.116],[1.286,.116,.111],[1.352,.118,.102],
  ], 80, 65, (x, y, z) => {
    const front = Math.max(0, z / .23);
    const navel = gauss(x, .014) * gauss(y - .875, .012);
    return [x - .022 + .039 * smooth(y, .84, 1.26), y,
      z - .015 - .022 * smooth(y, .94, 1.2) + (.048 * gauss(y - .88, .18) - .013 * navel) * front ** 3];
  });
  root.updateMatrixWorld(true);
  brocade(waist, mats);
  necklace(root, torso, waist, body, mats, 80);
  // Keep the part of the belly under the waistband attached to the hips
  // as the child inclines the upper chest for the bow.
  bind(root, "Belly", [torso], mats.skin, [waist, body], torsoWeights);
  for (const { hip, knee, foot, side } of legs) {
    const label = side < 0 ? "R" : "L";
    for (const { geo, mat } of trousers.get(hip)) {
      bind(root, "Dhoti" + label + root.children.length, [geo], mat, [waist, hip, knee],
        y => y > .47 ? [0, 1 - smooth(y, .485, .678)] : [1, 1 - smooth(y, .251, .458)]);
    }
    const ankle = surface([[.052,.046],[.103,.068],[.16,.077],[.236,.075],[.27,.063]],
      28, 14, (x, y, z) => [x, y - .365, z]);
    add(knee, "Ankle" + label, ankle, mats.skin);
    bands(knee, -.231, .074, "Anklet" + label, mats, mats.gold);
  }
  for (const { shoulder, elbow, wrist, side } of arms) {
    const label = side < 0 ? "R" : "L";
    const sleeve = surface([
      [.633,.039],[.661,.049],[.716,.057],[.801,.076],[.858,.08],[.892,.081],
      [.938,.083],[1.018,.094],[1.093,.099],[1.135,.087],[1.175,.064],[1.191,.033],[1.199,.011],
    ], 36, 48, (x, y, z) => [x + shoulder.position.x - side * .038 * smooth(y, 1.115, 1.196),
      y, z + shoulder.position.z]);
    bind(root, "Arm" + label, [sleeve], mats.skin, [body, shoulder, elbow],
      y => y > 1 ? [0, 1 - smooth(y, 1.117, 1.227) * .37] : [1, 1 - smooth(y, .815, .963)]);
    bands(shoulder, -.124, .098, "Armlet" + label, mats, mats.jade);
    bands(elbow, -.179, .06, "Bangle" + label, mats, mats.ruby);
    if (side === 1) hand(wrist, mats.skin);
  }
}
