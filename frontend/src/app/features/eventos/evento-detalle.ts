import { Component, computed, inject, input, output, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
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
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);

  readonly cargando = signal(true);
  readonly actuando = signal(false);
  readonly error = signal<string | null>(null);
  readonly evento = signal<Evento | null>(null);
  readonly modalGrupo = signal(false);
  readonly nombreGrupo = signal('');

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

  readonly inicial = input<Evento>();
  readonly actualizado = output<Evento>();

  private actualizar(evento: Evento) {
    this.evento.set(evento);
    this.actualizado.emit(evento);
  }

  ngOnInit() {
    const seleccionado = this.inicial();
    if (seleccionado) {
      this.evento.set(seleccionado);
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
      const evento = await this.api.getEvento(id).toPromise();
      if (evento) this.actualizar(evento);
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
      this.actualizar(await this.api.inscribirseConferencia(e.id_evento).toPromise() ?? e);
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
      await this.api.cancelarInscripcion(e.id_evento).toPromise();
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
      await this.api.crearGrupo(e.id_evento, nombre).toPromise();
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
      await this.api.unirseGrupo(g.id_grupo).toPromise();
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
      await this.api.salirGrupo(g.id_grupo).toPromise();
      await this.cargar(e.id_evento);
      this.toast.ok('Has salido del grupo');
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.actuando.set(false);
    }
  }
}
