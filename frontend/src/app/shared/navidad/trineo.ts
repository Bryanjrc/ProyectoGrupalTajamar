import { Component, inject } from '@angular/core';
import { TemaNavidenoService } from '../../core/tema-navideno.service';

/**
 * Trineo de Papá Noel con renos que cruza la parte superior de la pantalla
 * de derecha a izquierda. Ciclo de 30 s (~11 s de cruce y espera fuera de
 * pantalla). Solo CSS, sin capturar clics.
 */
@Component({
  selector: 'app-trineo',
  standalone: true,
  template: `
    @if (tema.activo()) {
    <div class="trineo" aria-hidden="true">
      <div class="vuelo">
        <svg viewBox="0 0 420 140">
          <!-- Estela de estrellas -->
          <g fill="#ffd27a">
            <circle class="destello" cx="376" cy="48" r="2.6" />
            <circle class="destello" cx="396" cy="66" r="2" />
            <circle class="destello" cx="410" cy="38" r="2.2" />
            <circle class="destello" cx="386" cy="92" r="1.8" />
            <circle class="destello" cx="408" cy="104" r="2.4" />
            <circle class="destello" cx="414" cy="76" r="1.5" />
          </g>

          <!-- Reno delantero -->
          <g transform="translate(140 8)">
            <g class="reno reno--2">
              <path d="M46 84 L40 104 M58 86 L54 104 M90 86 L96 104 M100 84 L104 104" stroke="#8a4d22" stroke-width="5" stroke-linecap="round" />
              <ellipse cx="70" cy="72" rx="34" ry="16" fill="#9a5b2c" />
              <path d="M44 66 L26 48" stroke="#9a5b2c" stroke-width="10" stroke-linecap="round" />
              <ellipse cx="24" cy="46" rx="13" ry="8" fill="#9a5b2c" />
              <path d="M30 40 l6 -8 l4 7 z" fill="#8a4d22" />
              <circle cx="11" cy="47" r="3.6" fill="#e53935" />
              <circle cx="21" cy="43" r="1.7" fill="#2b1608" />
              <path d="M28 40 L26 28 M26 32 l-7 -5 M27 35 l7 -6 M34 40 L36 28 M36 31 l-6 -5" fill="none" stroke="#6b3d1c" stroke-width="3" stroke-linecap="round" />
              <path d="M38 58 L52 68" stroke="#c62828" stroke-width="2.5" stroke-linecap="round" />
              <circle cx="38" cy="58" r="3" fill="#ffd27a" />
            </g>
          </g>

          <!-- Reno trasero -->
          <g transform="translate(18 2)">
            <g class="reno">
              <path d="M46 84 L40 104 M58 86 L54 104 M90 86 L96 104 M100 84 L104 104" stroke="#8a4d22" stroke-width="5" stroke-linecap="round" />
              <ellipse cx="70" cy="72" rx="34" ry="16" fill="#9a5b2c" />
              <path d="M44 66 L26 48" stroke="#9a5b2c" stroke-width="10" stroke-linecap="round" />
              <ellipse cx="24" cy="46" rx="13" ry="8" fill="#9a5b2c" />
              <path d="M30 40 l6 -8 l4 7 z" fill="#8a4d22" />
              <circle cx="11" cy="47" r="3.6" fill="#e53935" />
              <circle cx="21" cy="43" r="1.7" fill="#2b1608" />
              <path d="M28 40 L26 28 M26 32 l-7 -5 M27 35 l7 -6 M34 40 L36 28 M36 31 l-6 -5" fill="none" stroke="#6b3d1c" stroke-width="3" stroke-linecap="round" />
              <path d="M38 58 L52 68" stroke="#c62828" stroke-width="2.5" stroke-linecap="round" />
              <circle cx="38" cy="58" r="3" fill="#ffd27a" />
            </g>
          </g>

          <!-- Riendas -->
          <path d="M160 60 C 190 50 226 55 258 68" fill="none" stroke="#ba1a1a" stroke-width="2" opacity=".8" />
          <path d="M36 58 C 80 46 130 48 160 58" fill="none" stroke="#ba1a1a" stroke-width="2" opacity=".8" />

          <!-- Trineo, Papá Noel y saco -->
          <g>
            <path d="M246 112 Q 302 126 366 112 q 9 -2 8 -11" fill="none" stroke="#d9a441" stroke-width="4" stroke-linecap="round" />
            <path d="M272 94 L274 114 M338 94 L338 114" stroke="#d9a441" stroke-width="3" stroke-linecap="round" />

            <path d="M338 62 Q 350 36 370 46 Q 378 60 366 76 L346 76 Z" fill="#9a5b2c" />
            <path d="M350 44 L364 48" stroke="#d9a441" stroke-width="3" stroke-linecap="round" />
            <rect x="356" y="34" width="14" height="12" rx="2" fill="#0d6e4e" />
            <rect x="341" y="40" width="13" height="10" rx="2" fill="#c62828" />

            <path d="M258 64 Q 258 98 286 100 L340 100 Q 362 98 362 78 L348 82 Q 340 92 326 92 L288 92 Q 270 90 268 64 Z" fill="#c62828" stroke="#8f1d1d" stroke-width="2" />
            <path d="M258 64 Q 270 72 300 72 L348 72" fill="none" stroke="#d9a441" stroke-width="3" stroke-linecap="round" />
            <path d="M344 62 Q 350 40 366 44 L366 56 Q 356 56 354 70 Z" fill="#a81f1f" />

            <path d="M306 62 Q 294 64 291 54" fill="none" stroke="#c62828" stroke-width="6" stroke-linecap="round" />
            <circle cx="291" cy="53" r="4" fill="#fff7e8" />
            <ellipse cx="318" cy="64" rx="14" ry="16" fill="#c62828" />
            <rect x="305" y="67" width="26" height="5" fill="#2b1608" />
            <rect x="314" y="66" width="7" height="7" rx="1" fill="#ffd27a" />
            <circle cx="318" cy="44" r="10" fill="#f2c29b" />
            <path d="M308 44 Q 310 60 318 60 Q 326 60 328 44 Q 320 50 308 44 Z" fill="#fff7e8" />
            <path d="M306 40 Q 310 22 328 28 L334 20 Q 336 34 328 40 Z" fill="#c62828" />
            <rect x="305" y="36" width="24" height="6" rx="3" fill="#fff7e8" />
            <circle cx="334" cy="20" r="4" fill="#fff7e8" />
            <circle cx="315" cy="43" r="1.4" fill="#2b1608" />
          </g>
        </svg>
      </div>
    </div>
    }
  `,
  styles: [
    `
      :host {
        position: fixed;
        top: clamp(4px, 1.6vh, 18px);
        left: 0;
        right: 0;
        z-index: 1250;
        height: 0;
        pointer-events: none;
      }

      .trineo {
        position: absolute;
        top: 0;
        left: 0;
        width: clamp(240px, 26vw, 360px);
        will-change: transform;
        animation: cruzar 30s linear infinite;
      }

      .vuelo {
        animation: flotar 2.4s ease-in-out infinite alternate;
      }

      svg {
        display: block;
        width: 100%;
        height: auto;
        overflow: visible;
        filter: drop-shadow(0 4px 6px #00382622);
      }

      .reno {
        animation: galope 0.55s ease-in-out infinite alternate;
      }

      .reno--2 {
        animation-delay: -0.22s;
      }

      .destello {
        animation: parpadeo 1.4s ease-in-out infinite alternate;
      }

      .destello:nth-child(even) {
        animation-delay: -0.7s;
      }

      @keyframes cruzar {
        0% {
          transform: translate3d(100vw, 0, 0);
        }
        36.67% {
          transform: translate3d(calc(-100% - 20px), 0, 0);
        }
        100% {
          transform: translate3d(calc(-100% - 20px), 0, 0);
        }
      }

      @keyframes flotar {
        from {
          transform: translateY(-4px);
        }
        to {
          transform: translateY(5px);
        }
      }

      @keyframes galope {
        from {
          transform: translateY(0);
        }
        to {
          transform: translateY(3px);
        }
      }

      @keyframes parpadeo {
        from {
          opacity: 0.3;
        }
        to {
          opacity: 1;
        }
      }

      @media (prefers-reduced-motion: reduce) {
        :host {
          display: none;
        }
      }
    `,
  ],
})
export class Trineo {
  readonly tema = inject(TemaNavidenoService);
}
