import { Component, computed, inject, input, output, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError, formatFechaHora, MODALIDAD_LABEL, TIPO_TRAYECTO_LABEL, diasResumen, colorAvatar, iniciales, nombreCompleto } from '../../core/format';
import { TrayectoRespuesta, esDetalleMiembro } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { MapView, MapaPunto } from '../../shared/map-view';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-trayecto-detalle',
  standalone: true,
  imports: [RouterLink, MapView, Icon],
  templateUrl: './trayecto-detalle.html',
  styleUrl: './trayecto-detalle.css',
})
export class TrayectoDetalle {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);

  readonly cargando = signal(true);
  readonly actuando = signal(false);
  readonly error = signal<string | null>(null);
  readonly trayecto = signal<TrayectoRespuesta | null>(null);

  readonly detalle = computed(() => {
    const t = this.trayecto();
    return t && esDetalleMiembro(t) ? t : null;
  });
  readonly puntos = computed<MapaPunto[]>(() => {
    const t = this.trayecto();
    if (!t) return [];
    return [
      { lat: Number(t.origen.latitud), lng: Number(t.origen.longitud), titulo: t.origen.direccion_texto, tipo: 'origen' },
      { lat: Number(t.destino.latitud), lng: Number(t.destino.longitud), titulo: t.destino.direccion_texto, tipo: 'destino' },
    ];
  });
  readonly esConductor = computed(() => {
    const d = this.detalle();
    const t = this.trayecto();
    return d?.es_conductor ?? (!!t && t.conductor.id_cursos_tajamar === this.auth.idCursoTajamar());
  });
  readonly esPasajero = computed(() => this.detalle()?.usuario_unido ?? false);

  readonly formatFechaHora = formatFechaHora;
  readonly modalidadLabel = (value: keyof typeof MODALIDAD_LABEL) => MODALIDAD_LABEL[value];
  readonly tipoLabel = (value: keyof typeof TIPO_TRAYECTO_LABEL) => TIPO_TRAYECTO_LABEL[value];
  readonly diasResumen = diasResumen;
  readonly colorAvatar = colorAvatar;
  readonly iniciales = iniciales;
  readonly nombreCompleto = nombreCompleto;

  readonly inicial = input<TrayectoRespuesta>();
  readonly actualizado = output<void>();
  readonly otroTrayecto = input(false);

  ngOnInit() {
    const seleccionado = this.inicial();
    if (seleccionado) {
      this.trayecto.set(seleccionado);
      this.cargando.set(false);
      return;
    }
    const id = Number(this.route.snapshot.paramMap.get('id'));
    void this.cargar(id);
  }

  private async cargar(id: number): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      this.trayecto.set(await firstValueFrom(this.api.getTrayecto(id)));
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  async unirse(): Promise<void> {
    const t = this.trayecto();
    if (!t || this.actuando()) return;
    this.actuando.set(true);
    try {
      this.trayecto.set(await firstValueFrom(this.api.unirseTrayecto(t.id_trayecto)));
      this.toast.ok('Te has unido al trayecto');
      this.actualizado.emit();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  async salir(): Promise<void> {
    const t = this.trayecto();
    if (!t || this.actuando()) return;
    this.actuando.set(true);
    try {
      this.trayecto.set(await firstValueFrom(this.api.salirTrayecto(t.id_trayecto)));
      this.toast.ok('Has salido del trayecto');
      this.actualizado.emit();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  async cancelar(): Promise<void> {
    const t = this.trayecto();
    if (!t || this.actuando()) return;
    this.actuando.set(true);
    try {
      this.trayecto.set(await firstValueFrom(this.api.cancelarTrayecto(t.id_trayecto)));
      this.toast.ok('Trayecto cancelado');
      this.actualizado.emit();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }
}
