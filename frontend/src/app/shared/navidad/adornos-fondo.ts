import { Component, inject } from '@angular/core';
import { TemaNavidenoService } from '../../core/tema-navideno.service';
import { ArteNavideno } from './arte-navideno';

/**
 * Ilustraciones navideñas de fondo (detrás del contenido). Las tarjetas y
 * bloques opacos las tapan en parte; se ven en márgenes y esquinas.
 */
@Component({
  selector: 'app-adornos-fondo',
  standalone: true,
  imports: [ArteNavideno],
  template: `
    @if (tema.activo()) {
      <div class="fondo" aria-hidden="true">
        <div class="fondo__izq">
          <app-arte-navideno tipo="arbol" [size]="300" />
        </div>
        <div class="fondo__der">
          <app-arte-navideno tipo="baston" [size]="118" />
          <app-arte-navideno tipo="muneco" [size]="150" />
          <app-arte-navideno tipo="calcetin" [size]="124" />
        </div>
        <app-arte-navideno class="fondo__regalo" tipo="regalo" [size]="92" />
        <app-arte-navideno class="fondo__estrella" tipo="estrella" [size]="54" />
        <app-arte-navideno class="fondo__campana" tipo="campana" [size]="68" />
      </div>
    }
  `,
  styles: [
    `
      .fondo {
        position: fixed;
        inset: 0;
        z-index: -1;
        overflow: hidden;
        pointer-events: none;
      }

      .fondo__izq {
        position: absolute;
        left: 0.5vw;
        bottom: -18px;
        opacity: 0.9;
      }

      .fondo__der {
        position: absolute;
        right: 1vw;
        bottom: -8px;
        display: flex;
        align-items: flex-end;
        gap: 6px;
        opacity: 0.92;
      }

      .fondo__regalo {
        position: absolute;
        right: 9vw;
        bottom: 150px;
        transform: rotate(-6deg);
        opacity: 0.85;
      }

      .fondo__estrella {
        position: absolute;
        left: 9vw;
        top: 120px;
        transform: rotate(-12deg);
        opacity: 0.45;
      }

      .fondo__campana {
        position: absolute;
        right: 6vw;
        top: 130px;
        transform: rotate(8deg);
        opacity: 0.4;
      }

      @media (max-width: 1023px) {
        .fondo {
          display: none;
        }
      }
    `,
  ],
})
export class AdornosFondo {
  readonly tema = inject(TemaNavidenoService);
}
