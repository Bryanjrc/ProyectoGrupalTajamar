import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  MODALIDAD_LABEL,
  TIPO_TRAYECTO_LABEL,
  colorAvatar,
  diasResumen,
  formatFechaHora,
  formatHora,
  iniciales,
  nombreCompleto,
} from '../core/format';
import {
  TrayectoDetalleMiembro,
  TrayectoRespuesta,
  esDetalleMiembro,
} from '../core/models';
import { Icon } from './icon';

@Component({
  selector: 'app-trayecto-card',
  standalone: true,
  imports: [RouterLink, Icon],
  templateUrl: './trayecto-card.html',
  styleUrl: './trayecto-card.css',
})
export class TrayectoCard {
  readonly trayecto = input.required<TrayectoRespuesta>();
  readonly modo = input<'tablon' | 'mios'>('tablon');
  readonly idCursoActual = input<number | null>(null);

  readonly unirse = output<void>();
  readonly salir = output<void>();
  readonly cancelar = output<void>();

  readonly colorAvatar = colorAvatar;
  readonly iniciales = iniciales;
  readonly nombreCompleto = nombreCompleto;

  readonly detalle = computed<TrayectoDetalleMiembro | null>(() => {
    const t = this.trayecto();
    return esDetalleMiembro(t) ? t : null;
  });

  readonly salida = computed(() => formatFechaHora(this.trayecto().fecha_hora_salida));
  readonly horaRegreso = computed(() => formatHora(this.trayecto().fecha_hora_regreso));
  readonly tipoLabel = computed(() => TIPO_TRAYECTO_LABEL[this.trayecto().tipo_trayecto]);
  readonly modalidadLabel = computed(() => MODALIDAD_LABEL[this.trayecto().modalidad]);
  readonly diasTexto = computed(() => diasResumen(this.trayecto().dias_recurrencia));
  readonly plazasArray = computed(() => Array.from({ length: this.trayecto().plazas_totales }));

  readonly esConductor = computed(() => {
    const d = this.detalle();
    if (d) return d.es_conductor;
    return this.trayecto().conductor.id_cursos_tajamar === this.idCursoActual();
  });

  readonly esPasajero = computed(() => this.detalle()?.usuario_unido ?? false);
}
