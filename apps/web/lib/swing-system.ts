"use client";

export interface SwingSystemOptions {
  entrance?: boolean;
  draught?: boolean;
  brush?: boolean;
  stiffness?: number;
  damping?: number;
}

export interface SwingSystem {
  push: (index: number, force: number) => void;
  destroy: () => void;
}

const SETTLE_EPSILON = 0.02;

/**
 * Spring-pendulum hanger physics that wakes on pointer interaction and stops when settled.
 */
export function createSwingSystem(
  container: HTMLElement,
  options: SwingSystemOptions = {}
): SwingSystem {
  const {
    entrance = false,
    draught = false,
    stiffness = 22,
    damping = 1.3,
  } = options;

  if (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    return {
      push() {},
      destroy() {},
    };
  }

  const supportsHover =
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  const effectiveDraught = Boolean(draught && supportsHover);
  const effectiveEntrance = Boolean(entrance && supportsHover);

  const cells = Array.from(container.querySelectorAll<HTMLElement>("[data-cell]"));
  const items = cells.map((cell, idx) => ({
    swing: cell.querySelector<HTMLElement>("[data-swing]"),
    shadow: cell.querySelector<HTMLElement>("[data-shadow]"),
    angle: effectiveEntrance ? (idx % 2 === 0 ? 1 : -1) * (5 + 4 * Math.random()) : 0,
    velocity: 0,
    phase: Math.random() * Math.PI * 2,
    freq: 0.32 + 0.18 * Math.random(),
  }));

  let animId: number | null = null;
  let destroyed = false;
  let lastTime = performance.now();

  function update(time: number) {
    if (destroyed) {
      animId = null;
      return;
    }

    const dt = Math.min((time - lastTime) / 1000, 0.05);
    lastTime = time;

    let anyActive = false;

    items.forEach((item) => {
      if (!item.swing) return;

      const ambient = effectiveDraught
        ? Math.sin(time * 0.001 * item.freq + item.phase) * 0.35
        : 0;
      const force = -stiffness * (item.angle - ambient) - damping * item.velocity;

      item.velocity += force * dt;
      item.angle += item.velocity * dt;

      if (
        !effectiveDraught &&
        Math.abs(item.angle) < SETTLE_EPSILON &&
        Math.abs(item.velocity) < SETTLE_EPSILON
      ) {
        item.angle = 0;
        item.velocity = 0;
        item.swing.style.transform = "";
        if (item.shadow) {
          item.shadow.style.transform = "";
        }
        return;
      }

      anyActive = true;
      item.swing.style.transform = `rotate(${item.angle.toFixed(3)}deg)`;

      if (item.shadow) {
        const xOffset = item.angle * 2.4;
        const scale = Math.max(0.2, 1 - Math.abs(item.angle) / 70);
        item.shadow.style.transform = `translateX(${xOffset.toFixed(2)}px) scaleX(${scale.toFixed(3)})`;
      }
    });

    if (anyActive || effectiveDraught) {
      animId = requestAnimationFrame(update);
    } else {
      animId = null;
    }
  }

  function startLoop() {
    if (destroyed || animId !== null) return;
    lastTime = performance.now();
    animId = requestAnimationFrame(update);
  }

  if (effectiveEntrance || effectiveDraught) {
    startLoop();
  }

  return {
    push(index: number, force: number) {
      if (destroyed || !items[index]) return;
      items[index].velocity += force;
      startLoop();
    },
    destroy() {
      destroyed = true;
      if (animId !== null) {
        cancelAnimationFrame(animId);
        animId = null;
      }
    },
  };
}
