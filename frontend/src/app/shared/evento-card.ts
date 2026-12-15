import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Evento } from '../core/models';
import {
  TIPO_EVENTO_LABEL,
  MESES,
  colorEtiqueta,
  formatRango,
} from '../core/format';
import { Icon } from './icon';

@Component({
  selector: 'app-evento-card',
  standalone: true,
  imports: [RouterLink, Icon],
  templateUrl: './evento-card.html',
  styleUrl: './evento-card.css',
})
export class EventoCard {
  readonly evento = input.required<Evento>();
  readonly mes = computed(() => MESES[Number(this.evento().fecha_inicio.slice(5, 7)) - 1].slice(0, 3));
  readonly color = computed(() => colorEtiqueta(this.evento().nombre_etiqueta));
  readonly tipoLabel = computed(() => TIPO_EVENTO_LABEL[this.evento().tipo_evento]);
  readonly rango = computed(() => formatRango(this.evento().fecha_inicio, this.evento().fecha_fin));
}
