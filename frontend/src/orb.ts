/**
 * Orbe de partículas em Three.js.
 *
 * A esfera respira sozinha quando ociosa e se deforma com o nível de áudio
 * quando o JARVIS fala — `setLevel` recebe 0..1 e o resto é interpolação.
 */
import * as THREE from "three";

export class Orb {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly camera: THREE.PerspectiveCamera;
  private readonly points: THREE.Points;
  private readonly base: Float32Array;
  private readonly material: THREE.PointsMaterial;

  private level = 0;
  private target = 0;
  private clock = new THREE.Clock();
  private frame = 0;

  constructor(canvas: HTMLCanvasElement, count = 4000) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

    this.camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
    this.camera.position.z = 3.2;

    // Distribuição de Fibonacci: espalha os pontos uniformemente na esfera,
    // sem os aglomerados nos polos que o sorteio ingênuo de lat/long produz.
    const positions = new Float32Array(count * 3);
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i++) {
      const y = 1 - (i / (count - 1)) * 2;
      const radius = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = golden * i;
      positions[i * 3] = Math.cos(theta) * radius;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = Math.sin(theta) * radius;
    }
    this.base = positions.slice();

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));

    this.material = new THREE.PointsMaterial({
      color: 0x4fd6ff,
      size: 0.015,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });

    this.points = new THREE.Points(geometry, this.material);
    this.scene.add(this.points);

    this.resize();
    addEventListener("resize", () => this.resize());
    this.renderer.setAnimationLoop(() => this.render());
  }

  /** Nível de áudio 0..1. Valores fora da faixa são limitados. */
  setLevel(value: number): void {
    this.target = Math.min(1, Math.max(0, value));
  }

  setColor(hex: number): void {
    this.material.color.setHex(hex);
  }

  private resize(): void {
    const w = innerWidth;
    const h = innerHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  private render(): void {
    const t = this.clock.getElapsedTime();
    // Suaviza a resposta: o nível bruto do analisador tremeria demais.
    this.level += (this.target - this.level) * 0.12;

    const attr = this.points.geometry.getAttribute("position") as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    const breathe = 1 + Math.sin(t * 0.9) * 0.02;

    for (let i = 0; i < arr.length; i += 3) {
      const x = this.base[i];
      const y = this.base[i + 1];
      const z = this.base[i + 2];
      // Ruído barato e determinístico — seno das coordenadas, sem lib de noise.
      const n = Math.sin(x * 4 + t * 1.6) * Math.cos(y * 4 - t * 1.2) * Math.sin(z * 4 + t);
      const scale = breathe + n * (0.05 + this.level * 0.45);
      arr[i] = x * scale;
      arr[i + 1] = y * scale;
      arr[i + 2] = z * scale;
    }
    attr.needsUpdate = true;

    this.points.rotation.y = t * 0.12;
    this.points.rotation.x = Math.sin(t * 0.25) * 0.15;
    this.material.opacity = 0.7 + this.level * 0.3;

    this.frame++;
    this.renderer.render(this.scene, this.camera);
  }

  /** Número de quadros já renderizados — usado nos testes de fumaça. */
  get frames(): number {
    return this.frame;
  }
}
