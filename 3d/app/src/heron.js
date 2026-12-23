// The guide. It flies ahead to wherever the reader is going, and waits there.
import * as THREE from "three";
import { plain } from "./materials.js";

const UP = new THREE.Vector3(0, 1, 0);
const ease = (a, b, x) => THREE.MathUtils.smoothstep(x, a, b);

export class Heron extends THREE.Group {
  constructor(parts) {
    super();
    const mat = plain({ roughness: 0.75 });
    this.body = parts.heron.clone();
    this.body.material = mat;
    this.body.castShadow = true;
    this.bird = new THREE.Group();
    this.bird.add(this.body);
    this.wings = [1, -1].map((side) => {
      const mirror = new THREE.Group();
      mirror.scale.z = side;
      const arm = new THREE.Group();
      arm.position.set(0.06, 0.045, -0.055);
      const hand = new THREE.Group();
      hand.position.set(0, 0, -0.42);
      for (const [g, part] of [[arm, parts.arm], [hand, parts.hand]]) {
        const m = part.clone();
        m.material = mat;
        m.castShadow = true;
        g.add(m);
      }
      arm.add(hand);
      mirror.add(arm);
      this.bird.add(mirror);
      return { arm, hand };
    });
    this.add(this.bird);
    this.scale.setScalar(1.12);
    this.flying = 0;
    this.beat = 0;
    this.heading = Math.PI;
    this.route = null;
  }

  /** perch: { at: Vector3 (feet), face: radians } or { round: Vector3, radius } to circle. */
  perch(p) {
    this.goal = p;
    this.route = null;
    this.angle = 0;
    if (p.round) this.position.set(p.round.x + p.radius, p.round.y, p.round.z);
    else this.place(p.at);
    this.heading = p.face ?? Math.PI / 2;
  }

  place(feet) {
    this.position.copy(feet).addScaledVector(UP, 0.555 * this.scale.y);
  }

  go(p) {
    if (this.goal === p) return;
    this.goal = p;
    const from = this.position.clone();
    const to = p.round ? new THREE.Vector3(p.radius, 0, 0).add(p.round) : p.at.clone().addScaledVector(UP, 0.555 * this.scale.y);
    const d = from.distanceTo(to), lift = Math.min(7, 1 + d * 0.14);
    const dir = new THREE.Vector3(Math.cos(this.heading), 0, -Math.sin(this.heading));
    this.route = new THREE.CubicBezierCurve3(from, from.clone().addScaledVector(dir, d * 0.22).addScaledVector(UP, lift), to.clone().lerp(from, 0.3).addScaledVector(UP, lift * 0.8), to);
    this.time = 0;
    this.span = THREE.MathUtils.clamp(d / 11, 1.8, 7.5);
  }

  update(dt, t) {
    let want = null, speed = 1;
    if (this.route) {
      this.time += dt / this.span;
      const k = Math.min(this.time, 1), s = ease(0, 1, k) * 0.7 + k * 0.3;
      const next = this.route.getPoint(s);
      want = next.clone().sub(this.position);
      this.position.copy(next);
      this.flying = Math.min(ease(0, 0.09, k), this.goal.round ? 1 : 1 - ease(0.95, 1, k));
      speed = k < 0.25 || (k > 0.88 && !this.goal.round) ? 1.35 : 1;
      if (k >= 1) {
        this.route = null;
        this.angle = 0;
      }
    } else if (this.goal?.round) {
      this.angle -= (dt * 7.5) / this.goal.radius;
      const next = new THREE.Vector3(Math.cos(this.angle), 0.08 * Math.sin(t * 0.5), Math.sin(this.angle)).multiplyScalar(this.goal.radius);
      // Climb with the reader rather than jumping between tiers.
      const y = THREE.MathUtils.damp(this.position.y, this.goal.round.y + next.y, 0.8, dt);
      next.add(this.goal.round).setY(y);
      want = next.clone().sub(this.position);
      this.position.copy(next);
      this.flying = 1;
    } else this.flying = Math.max(0, this.flying - dt * 4);

    let bank = 0, pitch = 0;
    if (want && want.lengthSq() > 1e-8) {
      const h = Math.atan2(-want.z, want.x);
      const turn = Math.atan2(Math.sin(h - this.heading), Math.cos(h - this.heading));
      this.heading += turn * (1 - Math.exp(-dt * 5));
      bank = THREE.MathUtils.clamp(turn * 1.2, -0.6, 0.6);
      pitch = Math.asin(THREE.MathUtils.clamp(want.y / want.length(), -0.8, 0.8)) * 0.6;
    } else if (this.goal?.face !== undefined) {
      const turn = Math.atan2(Math.sin(this.goal.face - this.heading), Math.cos(this.goal.face - this.heading));
      this.heading += turn * (1 - Math.exp(-dt * 2));
    }
    this.rotation.y = this.heading;
    this.bird.rotation.z = THREE.MathUtils.damp(this.bird.rotation.z, pitch * this.flying, 5, dt);
    this.bird.rotation.x = THREE.MathUtils.damp(this.bird.rotation.x, bank * this.flying, 3, dt);
    this.body.morphTargetInfluences[0] = this.flying;
    // Herons row: slow deep downstroke, the hand trailing the arm. Between beats it breathes.
    this.beat += dt * 9.2 * speed * this.flying;
    const glide = this.goal?.round ? 0.45 + 0.55 * ease(-0.2, 0.5, Math.sin(t * 0.7)) : 1;
    const open = ease(0.05, 0.75, this.flying);
    for (const { arm, hand } of this.wings) {
      arm.visible = open > 0.01;
      arm.scale.set(0.35 + 0.65 * open, 1, Math.max(0.05, open));
      arm.rotation.x = 0.16 + Math.sin(this.beat) * 0.62 * glide;
      hand.rotation.x = -0.12 + Math.sin(this.beat - 1.15) * 0.5 * glide;
    }
    this.bird.position.y = -Math.sin(this.beat - 0.4) * 0.06 * this.flying * glide;
    if (!this.flying) this.bird.rotation.y = Math.sin(t * 0.23) * Math.sin(t * 0.11) * 0.25;
    else this.bird.rotation.y *= 0.9;
  }
}
