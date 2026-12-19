import { Component, input } from '@angular/core';

export type TipoArteNavideno =
  | 'arbol'
  | 'muneco'
  | 'calcetin'
  | 'baston'
  | 'regalo'
  | 'estrella'
  | 'campana'
  | 'bola'
  | 'bola-oro';

/**
 * Ilustraciones navideñas vectoriales (estilo plano, paleta de la web).
 * Sin imágenes externas ni peticiones: SVG inline escalable.
 */
@Component({
  selector: 'app-arte-navideno',
  standalone: true,
  template: `
    @switch (tipo()) {
      @case ('arbol') {
        <svg viewBox="0 0 120 160" [style.width.px]="size()" aria-hidden="true">
          <rect x="53" y="136" width="14" height="18" rx="3" fill="#8a4d22" />
          <path d="M60 24 L82 58 Q85 62 79 62 H41 Q35 62 38 58 Z" fill="#0d6e4e" />
          <path d="M60 50 L93 98 Q96 104 89 104 H31 Q24 104 27 98 Z" fill="#0b6646" />
          <path d="M60 82 L103 140 Q107 148 98 148 H22 Q13 148 17 140 Z" fill="#00543a" />
          <path
            d="M60 2 L65 12 L76 14 L68 22 L70 33 L60 28 L50 33 L52 22 L44 14 L55 12 Z"
            fill="#ffd27a"
            stroke="#d9a441"
            stroke-width="2"
            stroke-linejoin="round"
          />
          <circle cx="48" cy="56" r="4.5" fill="#d63636" />
          <circle cx="72" cy="70" r="4" fill="#ffd27a" />
          <circle cx="44" cy="90" r="5" fill="#ffd27a" />
          <circle cx="78" cy="92" r="4.5" fill="#d63636" />
          <circle cx="60" cy="76" r="3.5" fill="#fff7e8" />
          <circle cx="34" cy="126" r="5" fill="#d63636" />
          <circle cx="86" cy="124" r="5" fill="#ffd27a" />
          <circle cx="60" cy="112" r="4" fill="#d63636" />
          <circle cx="50" cy="134" r="3.5" fill="#fff7e8" />
        </svg>
      }
      @case ('muneco') {
        <svg viewBox="0 0 100 120" [style.width.px]="size()" aria-hidden="true">
          <path d="M40 82 L33 106" stroke="#b06a33" stroke-width="14" stroke-linecap="round" />
          <path d="M60 82 L67 106" stroke="#b06a33" stroke-width="14" stroke-linecap="round" />
          <path d="M34 56 L14 46" stroke="#b06a33" stroke-width="13" stroke-linecap="round" />
          <path d="M66 56 L86 46" stroke="#b06a33" stroke-width="13" stroke-linecap="round" />
          <rect x="30" y="42" width="40" height="46" rx="18" fill="#b06a33" />
          <circle cx="50" cy="28" r="19" fill="#b06a33" />
          <path d="M24 50 l4 -4 M76 50 l-4 -4" stroke="#fff7e8" stroke-width="3" stroke-linecap="round" />
          <path d="M35 100 l6 2 M65 100 l-6 2" stroke="#fff7e8" stroke-width="3" stroke-linecap="round" />
          <circle cx="43" cy="26" r="2.6" fill="#3a1e0d" />
          <circle cx="57" cy="26" r="2.6" fill="#3a1e0d" />
          <path d="M43 34 Q50 40 57 34" fill="none" stroke="#fff7e8" stroke-width="2.6" stroke-linecap="round" />
          <circle cx="37" cy="33" r="3" fill="#e88b8b" opacity=".55" />
          <circle cx="63" cy="33" r="3" fill="#e88b8b" opacity=".55" />
          <circle cx="50" cy="55" r="3.4" fill="#d63636" />
          <circle cx="50" cy="67" r="3.4" fill="#0d6e4e" />
          <circle cx="50" cy="79" r="3.4" fill="#d63636" />
          <path d="M50 44 l-8 -4 v8 z M50 44 l8 -4 v8 z" fill="#d63636" />
        </svg>
      }
      @case ('calcetin') {
        <svg viewBox="0 0 90 120" [style.width.px]="size()" aria-hidden="true">
          <path d="M34 8 q0 -7 10 -5" stroke="#d9a441" stroke-width="3" fill="none" stroke-linecap="round" />
          <path d="M26 22 H64 V76 Q64 96 44 98 L22 100 Q8 100 8 88 Q8 78 22 76 L26 74 Z" fill="#c62828" />
          <path d="M8 86 Q8 100 24 99 L38 97 Q20 92 20 80 Z" fill="#fff7e8" />
          <path d="M64 68 H44 Q62 76 64 88 Z" fill="#a81f1f" />
          <rect x="20" y="8" width="50" height="22" rx="8" fill="#fff7e8" stroke="#e6dcc8" stroke-width="2" />
          <circle cx="34" cy="48" r="3" fill="#fff7e8" />
          <circle cx="48" cy="58" r="3" fill="#fff7e8" />
          <circle cx="36" cy="68" r="2.5" fill="#ffd27a" />
          <circle cx="52" cy="40" r="2.5" fill="#ffd27a" />
        </svg>
      }
      @case ('baston') {
        <svg viewBox="0 0 90 150" [style.width.px]="size()" aria-hidden="true">
          <path
            d="M36 142 V54 a20 20 0 0 1 40 0 v10"
            fill="none"
            stroke="#fff7e8"
            stroke-width="16"
            stroke-linecap="round"
          />
          <path
            d="M36 142 V54 a20 20 0 0 1 40 0 v10"
            fill="none"
            stroke="#d63636"
            stroke-width="16"
            stroke-dasharray="10 12"
            stroke-linecap="butt"
          />
        </svg>
      }
      @case ('regalo') {
        <svg viewBox="0 0 100 100" [style.width.px]="size()" aria-hidden="true">
          <rect x="18" y="42" width="64" height="48" rx="6" fill="#0d6e4e" />
          <rect x="12" y="30" width="76" height="18" rx="5" fill="#2f8f5b" />
          <rect x="44" y="30" width="12" height="60" fill="#d9a441" />
          <path d="M50 30 C38 12 22 18 34 28 Z" fill="#ffd27a" stroke="#d9a441" stroke-width="2" />
          <path d="M50 30 C62 12 78 18 66 28 Z" fill="#ffd27a" stroke="#d9a441" stroke-width="2" />
          <circle cx="50" cy="30" r="5" fill="#d9a441" />
        </svg>
      }
      @case ('estrella') {
        <svg viewBox="0 0 80 80" [style.width.px]="size()" aria-hidden="true">
          <path
            d="M40 4 L49 24 L71 27 L55 43 L59 65 L40 54 L21 65 L25 43 L9 27 L31 24 Z"
            fill="#ffd27a"
            stroke="#d9a441"
            stroke-width="3"
            stroke-linejoin="round"
          />
        </svg>
      }
      @case ('campana') {
        <svg viewBox="0 0 80 90" [style.width.px]="size()" aria-hidden="true">
          <rect x="34" y="4" width="12" height="10" rx="4" fill="#ffd27a" />
          <path
            d="M40 10 C22 10 18 30 18 46 L12 62 Q10 68 18 68 H62 Q70 68 68 62 L62 46 C62 30 58 10 40 10 Z"
            fill="#d9a441"
            stroke="#b8842c"
            stroke-width="2"
          />
          <path d="M28 28 Q26 44 22 58" fill="none" stroke="#ffe6a8" stroke-width="4" stroke-linecap="round" opacity=".7" />
          <circle cx="40" cy="75" r="7" fill="#b8842c" />
        </svg>
      }
      @case ('bola') {
        <svg viewBox="0 0 70 90" [style.width.px]="size()" aria-hidden="true">
          <rect x="27" y="4" width="16" height="12" rx="3" fill="#d9a441" />
          <circle cx="35" cy="50" r="28" fill="#c62828" />
          <path d="M9 44 Q35 54 61 44" fill="none" stroke="#ffd27a" stroke-width="4" opacity=".9" />
          <ellipse cx="25" cy="36" rx="7" ry="10" fill="#fff" opacity=".28" transform="rotate(-25 25 36)" />
        </svg>
      }
      @case ('bola-oro') {
        <svg viewBox="0 0 70 90" [style.width.px]="size()" aria-hidden="true">
          <rect x="27" y="4" width="16" height="12" rx="3" fill="#c62828" />
          <circle cx="35" cy="50" r="28" fill="#d9a441" />
          <path d="M9 44 Q35 54 61 44" fill="none" stroke="#fff7e8" stroke-width="4" opacity=".9" />
          <ellipse cx="25" cy="36" rx="7" ry="10" fill="#fff" opacity=".35" transform="rotate(-25 25 36)" />
        </svg>
      }
    }
  `,
  styles: [
    `
      :host {
        display: inline-block;
        flex: none;
        line-height: 0;
      }
      svg {
        display: block;
        height: auto;
      }
    `,
  ],
})
export class ArteNavideno {
  readonly tipo = input.required<TipoArteNavideno>();
  readonly size = input(96);
}
