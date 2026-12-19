import { Component } from '@angular/core';
import { ArteNavideno } from './arte-navideno';

/** Onda de pino que recorre todo el ancho (24 arcos de 50 unidades = 1200). */
const ONDA = 'M0 4 q25 16 50 0' + ' t50 0'.repeat(23);

/**
 * Guirnalda de pino con luces y bolas colgantes para el borde inferior
 * del navbar. Solo se monta con el modo navideño activo.
 */
@Component({
  selector: 'app-guirnalda',
  standalone: true,
  imports: [ArteNavideno],
  template: `
    <div class="guirnalda" aria-hidden="true">
      <svg class="pino" viewBox="0 0 1200 28" preserveAspectRatio="none">
        <path class="tallo" [attr.d]="onda" />
        <path class="agujas" [attr.d]="onda" />
      </svg>
      <div class="luces"></div>
      <div class="bolas">
        @for (i of bolas; track i) {
          <app-arte-navideno [tipo]="i % 2 ? 'bola-oro' : 'bola'" [size]="18" />
        }
      </div>
    </div>
  `,
  styles: [
    `
      :host {
        display: block;
        pointer-events: none;
      }

      .guirnalda {
        position: relative;
        height: 30px;
      }

      .pino {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 18px;
        overflow: visible;
      }

      .tallo {
        fill: none;
        stroke: #0b6646;
        stroke-width: 8;
        stroke-linecap: round;
        stroke-linejoin: round;
      }

      .agujas {
        fill: none;
        stroke: #2f8f5b;
        stroke-width: 3.5;
        stroke-linecap: round;
        stroke-dasharray: 1 10;
      }

      .luces {
        position: absolute;
        inset: 0;
        background:
          radial-gradient(circle, #ffd27a 0 2px, transparent 2.6px) 8px 82% / 56px 100% repeat-x,
          radial-gradient(circle, #ff8a65 0 1.8px, transparent 2.4px) 36px 64% / 56px 100% repeat-x,
          radial-gradient(circle, #fff7e8 0 1.6px, transparent 2.2px) 22px 100% / 56px 100% repeat-x;
        filter: drop-shadow(0 0 2px #ffd27a);
        animation: parpadeo 2.6s ease-in-out infinite alternate;
      }

      .bolas {
        position: absolute;
        top: 7px;
        left: 0;
        right: 0;
        display: flex;
        justify-content: space-around;
        align-items: flex-start;
        padding: 0 3%;
      }

      .bolas app-arte-navideno {
        transform-origin: 50% 0;
        animation: balanceo 3.4s ease-in-out infinite alternate;
      }

      .bolas app-arte-navideno:nth-child(even) {
        animation-delay: -1.2s;
      }

      @keyframes parpadeo {
        from {
          opacity: 0.45;
        }
        to {
          opacity: 0.95;
        }
      }

      @keyframes balanceo {
        from {
          transform: rotate(-3deg);
        }
        to {
          transform: rotate(3deg);
        }
      }

      @media (prefers-reduced-motion: reduce) {
        .luces,
        .bolas app-arte-navideno {
          animation: none;
        }
      }
    `,
  ],
})
export class Guirnalda {
  readonly onda = ONDA;
  readonly bolas = [0, 1, 2, 3, 4, 5, 6, 7];
}
