import { Component, inject } from '@angular/core';
import { TemaNavidenoService } from '../core/tema-navideno.service';

interface Copo {
  x: number;
  tam: number;
  duracion: number;
  retraso: number;
  deriva: number;
  opacidad: number;
  blur: boolean;
  cristal: boolean;
}

/** Genera copos con valores estables (misma nieve en cada recarga). */
function crearCopos(cantidad: number): Copo[] {
  let semilla = 20251224;
  const azar = (): number => {
    semilla = (semilla * 1103515245 + 12345) % 2147483648;
    return semilla / 2147483648;
  };

  return Array.from({ length: cantidad }, (_, i) => {
    // Uno de cada siete copos es un cristal de nieve de 6 puntas.
    if (i % 7 === 0) {
      const duracion = 11 + azar() * 7;
      return {
        x: azar() * 100,
        tam: 9 + Math.round(azar() * 3),
        duracion,
        retraso: -azar() * duracion,
        deriva: (azar() * 2 - 1) * 38,
        opacidad: 0.8 + azar() * 0.15,
        blur: false,
        cristal: true,
      };
    }

    const tam = 3 + Math.round(azar() * 6);
    const lejano = tam <= 4;
    const duracion = lejano ? 16 + azar() * 10 : 10 + azar() * 8;
    return {
      x: azar() * 100,
      tam,
      duracion,
      retraso: -azar() * duracion,
      deriva: (azar() * 2 - 1) * (lejano ? 18 : 42),
      opacidad: lejano ? 0.5 : 0.68 + azar() * 0.27,
      blur: lejano,
      cristal: false,
    };
  });
}

/**
 * Capa decorativa de nieve. Solo se pinta con el modo navideño activo,
 * no captura clics y respeta `prefers-reduced-motion`.
 */
@Component({
  selector: 'app-nieve',
  standalone: true,
  template: `
    @if (tema.activo()) {
      <div class="nieve" aria-hidden="true">
        @for (c of copos; track $index) {
          <span
            class="copo"
            [class.copo--cristal]="c.cristal"
            [style.left.%]="c.x"
            [style.width.px]="c.tam"
            [style.height.px]="c.tam"
            [style.opacity]="c.opacidad"
            [style.filter]="c.blur ? 'blur(1px)' : null"
            [style.--deriva]="c.deriva + 'px'"
            [style.--dur]="c.duracion + 's'"
            [style.--retraso]="c.retraso + 's'"
          >
            @if (c.cristal) {
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="#f4fbff"
                stroke-width="1.6"
                stroke-linecap="round"
              >
                <path
                  d="M12 2v20M2.8 7l18.4 10M21.2 7L2.8 17M12 6l-2.4-2.4M12 6l2.4-2.4M12 18l-2.4 2.4M12 18l2.4 2.4M5.1 9.8l.5-3.2M5.1 9.8l-3.2.5M18.9 14.2l-.5 3.2M18.9 14.2l3.2-.5M5.1 14.2l.5 3.2M5.1 14.2l-3.2-.5M18.9 9.8l-.5-3.2M18.9 9.8l3.2.5"
                />
              </svg>
            }
          </span>
        }
      </div>
    }
  `,
  styles: [
    `
      .nieve {
        position: fixed;
        inset: 0;
        z-index: 1100;
        overflow: hidden;
        pointer-events: none;
      }

      .copo {
        position: absolute;
        top: -3vh;
        border-radius: 50%;
        animation-name: caer;
        animation-duration: var(--dur, 14s);
        animation-delay: var(--retraso, 0s);
        animation-timing-function: linear;
        animation-iteration-count: infinite;
        will-change: transform;
      }

      .copo:not(.copo--cristal) {
        background: radial-gradient(circle at 32% 28%, #fff 0 42%, #d6eaf7 72%, #a9c9df 100%);
        box-shadow: 0 0 7px #7fa8c2aa;
      }

      .copo--cristal {
        border-radius: 0;
        filter: drop-shadow(0 0 3px #6f9ab5cc);
      }

      .copo--cristal svg {
        display: block;
        width: 100%;
        height: 100%;
        animation: girar 7s linear infinite;
      }

      @keyframes caer {
        from {
          transform: translate3d(0, -4vh, 0);
        }
        50% {
          transform: translate3d(var(--deriva, 0px), 52vh, 0);
        }
        to {
          transform: translate3d(calc(var(--deriva, 0px) * -0.4), 106vh, 0);
        }
      }

      @keyframes girar {
        to {
          transform: rotate(360deg);
        }
      }

      @media (prefers-reduced-motion: reduce) {
        .nieve {
          display: none;
        }
      }
    `,
  ],
})
export class Nieve {
  readonly tema = inject(TemaNavidenoService);
  readonly copos = crearCopos(72);
}
