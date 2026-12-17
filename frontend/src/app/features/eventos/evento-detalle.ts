import { Component, computed, effect, inject, input, linkedSignal, output, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { extraerMensajeError, formatRango, TIPO_EVENTO_LABEL, iniciales, nombreCompleto, colorAvatar } from '../../core/format';
import { Evento, GrupoHackathon } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-evento-detalle',
  standalone: true,
  imports: [RouterLink, FormsModule, Icon],
  templateUrl: './evento-detalle.html',
  styleUrl: './evento-detalle.css',
})
export class EventoDetalle {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);

  readonly cargando = signal(true);
  readonly actuando = signal(false);
  readonly error = signal<string | null>(null);
  readonly inicial = input<Evento>();
  readonly evento = linkedSignal(() => this.inicial() ?? null);
  readonly modalGrupo = signal(false);
  readonly nombreGrupo = signal('');
  readonly finalizado = signal(false);

  constructor() {
    effect((limpiar) => {
      const evento = this.evento();
      if (!evento) return;
      const fin = Date.parse(evento.fecha_fin);
      let temporizador: ReturnType<typeof setTimeout>;
      const comprobar = () => {
        const restante = fin - Date.now();
        this.finalizado.set(restante <= 0);
        // Evita superar el límite de setTimeout en eventos lejanos.
        if (restante > 0) temporizador = setTimeout(comprobar, Math.min(restante, 86_400_000));
      };
      comprobar();
      limpiar(() => clearTimeout(temporizador));
    });
  }

  readonly rango = computed(() => {
    const e = this.evento();
    return e ? formatRango(e.fecha_inicio, e.fecha_fin) : '';
  });
  readonly tipoLabel = computed(() => {
    const e = this.evento();
    return e ? TIPO_EVENTO_LABEL[e.tipo_evento] : '';
  });
  readonly iniciales = iniciales;
  readonly nombreCompleto = nombreCompleto;
  readonly colorAvatar = colorAvatar;

  readonly actualizado = output<Evento>();
  readonly editar = output<Evento>();
  readonly eliminado = output<number>();
  readonly errorEliminar = signal('');

  abrirEdicion(e: Evento) {
    if (this.inicial()) this.editar.emit(e);
    else void this.router.navigate(['/eventos'], { queryParams: { editar: e.id_evento } });
  }

  async eliminar(dialogo: HTMLDialogElement) {
    const e = this.evento();
    if (!e?.puede_gestionar || this.actuando()) return;
    this.actuando.set(true);
    try {
      await firstValueFrom(this.api.eliminarEvento(e.id_evento));
      dialogo.close();
      this.toast.ok('Evento eliminado');
      if (this.inicial()) this.eliminado.emit(e.id_evento);
      else await this.router.navigate(['/eventos'], { replaceUrl: true });
    } catch (err) {
      this.errorEliminar.set(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  private actualizar(evento: Evento) {
    this.evento.set(evento);
    this.actualizado.emit(evento);
  }

  ngOnInit() {
    if (this.inicial()) {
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
      this.actualizar(await firstValueFrom(this.api.getEvento(id)));
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  async inscribirse(): Promise<void> {
    const e = this.evento();
    if (!e || this.actuando()) return;
    this.actuando.set(true);
    try {
      this.actualizar(await firstValueFrom(this.api.inscribirseConferencia(e.id_evento)));
      this.toast.ok('Inscripción registrada');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  async cancelarInscripcion(): Promise<void> {
    const e = this.evento();
    if (!e || this.actuando()) return;
    this.actuando.set(true);
    try {
      await firstValueFrom(this.api.cancelarInscripcion(e.id_evento));
      await this.cargar(e.id_evento);
      this.toast.ok('Inscripción cancelada');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  abrirCrearGrupo(): void {
    this.nombreGrupo.set('');
    this.modalGrupo.set(true);
  }

  async crearGrupo(): Promise<void> {
    const e = this.evento();
    const nombre = this.nombreGrupo().trim();
    if (!e || !nombre || this.actuando()) return;
    this.actuando.set(true);
    try {
      await firstValueFrom(this.api.crearGrupo(e.id_evento, nombre));
      this.modalGrupo.set(false);
      await this.cargar(e.id_evento);
      this.toast.ok('Grupo creado y unión registrada');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  async unirseGrupo(g: GrupoHackathon): Promise<void> {
    if (this.actuando()) return;
    const e = this.evento();
    if (!e) return;
    this.actuando.set(true);
    try {
      await firstValueFrom(this.api.unirseGrupo(g.id_grupo));
      await this.cargar(e.id_evento);
      this.toast.ok('Te has unido al grupo');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }

  async salirGrupo(g: GrupoHackathon): Promise<void> {
    if (this.actuando()) return;
    const e = this.evento();
    if (!e) return;
    this.actuando.set(true);
    try {
      await firstValueFrom(this.api.salirGrupo(g.id_grupo));
      await this.cargar(e.id_evento);
      this.toast.ok('Has salido del grupo');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }
}
