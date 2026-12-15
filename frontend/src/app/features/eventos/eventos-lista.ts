import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError, claveMes, nombreMes, sumarMeses, isoDiaLocal, desdeInputDatetimeLocal } from '../../core/format';
import { Etiqueta, Evento, EventoCreate, TipoEvento } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EventoCard } from '../../shared/evento-card';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-eventos-lista',
  standalone: true,
  imports: [FormsModule, Icon, EventoCard],
  templateUrl: './eventos-lista.html',
  styleUrl: './eventos-lista.css',
})
export class EventosLista {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);

  readonly cargando = signal(true);
  readonly creando = signal(false);
  readonly modalCrear = signal(false);
  readonly error = signal<string | null>(null);
  readonly eventos = signal<Evento[]>([]);
  readonly etiquetas = signal<Etiqueta[]>([]);
  readonly etiquetasFiltro = signal<Pick<Etiqueta, 'id_etiqueta' | 'nombre_etiqueta'>[]>([]);
  readonly misCursos = computed(() => this.etiquetas().filter(e => e.id_curso !== null));
  readonly comunes = computed(() => this.etiquetas().filter(e => e.id_curso === null));

  readonly vista = signal<'lista' | 'calendario'>('lista');
  readonly mes = signal(claveMes(new Date()));
  readonly busqueda = signal('');
  readonly tipoFiltro = signal<TipoEvento | ''>('');
  readonly etiquetaFiltro = signal<number | null>(null);

  readonly form = signal<EventoCreate>({
    titulo: '',
    descripcion: '',
    tipo_evento: 'CONFERENCIA',
    id_etiqueta: 0,
    fecha_inicio: '',
    fecha_fin: '',
    ubicacion: '',
  });

  readonly tituloMes = computed(() => nombreMes(this.mes()));
  readonly eventosMes = computed(() => {
    const clave = this.mes();
    return this.eventos().filter((e) => e.fecha_inicio?.slice(0, 7) === clave);
  });

  constructor() {
    void this.cargarInicial();
  }

  async cargarInicial(): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      const [eventos, etiquetas] = await Promise.all([
        this.api.getEventos().toPromise().then((x) => x ?? []),
        this.api.getEtiquetas().toPromise().then((x) => x ?? []),
      ]);
      this.eventos.set(eventos);
      this.etiquetas.set(etiquetas);
      // El calendario también permite buscar actividades publicadas por otros cursos.
      const filtros = new Map<number, Pick<Etiqueta, 'id_etiqueta' | 'nombre_etiqueta'>>();
      for (const e of [...etiquetas, ...eventos]) {
        filtros.set(e.id_etiqueta, { id_etiqueta: e.id_etiqueta, nombre_etiqueta: e.nombre_etiqueta });
      }
      this.etiquetasFiltro.set([...filtros.values()]);
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  async aplicarFiltros(): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      const items = await this.api
        .getEventos({
          q: this.busqueda().trim(),
          tipo_evento: this.tipoFiltro(),
          id_etiqueta: this.etiquetaFiltro(),
          mes: this.vista() === 'calendario' ? this.mes() : undefined,
        })
        .toPromise();
      this.eventos.set(items ?? []);
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  moverMes(delta: number): void {
    this.mes.set(sumarMeses(this.mes(), delta));
    void this.aplicarFiltros();
  }

  abrirCrear(): void {
    const curso = this.auth.cursoActivo()?.id_curso;
    const etiqueta = this.misCursos().find(e => e.id_curso === curso) ?? this.comunes()[0];
    if (!etiqueta) {
      this.toast.error('No se han podido cargar las etiquetas de tus cursos.');
      return;
    }
    const ahora = new Date();
    ahora.setSeconds(0, 0);
    const fin = new Date(ahora.getTime() + 60 * 60 * 1000);
    const valorInicio = `${isoDiaLocal(ahora)}T${String(ahora.getHours()).padStart(2, '0')}:${String(ahora.getMinutes()).padStart(2, '0')}:00`;
    const valorFin = `${isoDiaLocal(fin)}T${String(fin.getHours()).padStart(2, '0')}:${String(fin.getMinutes()).padStart(2, '0')}:00`;
    this.form.set({
      titulo: '',
      descripcion: '',
      tipo_evento: 'CONFERENCIA',
      id_etiqueta: etiqueta.id_etiqueta,
      fecha_inicio: valorInicio,
      fecha_fin: valorFin,
      ubicacion: '',
    });
    this.modalCrear.set(true);
  }

  cerrarCrear(): void {
    if (!this.creando()) this.modalCrear.set(false);
  }

  async crearEvento(): Promise<void> {
    if (this.creando()) return;
    const f = this.form();
    if (!f.titulo.trim() || !f.fecha_inicio || !f.fecha_fin) {
      this.toast.error('Completa título y fechas del evento');
      return;
    }
    if (new Date(f.fecha_fin) <= new Date(f.fecha_inicio)) {
      this.toast.error('La fecha final debe ser posterior a la inicial');
      return;
    }
    this.creando.set(true);
    try {
      await this.api
        .crearEvento({
          ...f,
          titulo: f.titulo.trim(),
          descripcion: f.descripcion?.trim() || null,
          ubicacion: f.ubicacion?.trim() || null,
          fecha_inicio: desdeInputDatetimeLocal(f.fecha_inicio),
          fecha_fin: desdeInputDatetimeLocal(f.fecha_fin),
        })
        .toPromise();
      this.toast.ok('Evento creado correctamente');
      this.modalCrear.set(false);
      this.busqueda.set('');
      this.tipoFiltro.set('');
      this.etiquetaFiltro.set(null);
      this.mes.set(f.fecha_inicio.slice(0, 7));
      await this.aplicarFiltros();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.creando.set(false);
    }
  }

  actualizarTipo(tipo: TipoEvento): void {
    this.form.update((f) => ({ ...f, tipo_evento: tipo }));
  }

  actualizarInicio(valor: string): void {
    this.form.update((f) => ({ ...f, fecha_inicio: valor }));
  }

  actualizarFin(valor: string): void {
    this.form.update((f) => ({ ...f, fecha_fin: valor }));
  }

  actualizarTitulo(valor: string): void {
    this.form.update((f) => ({ ...f, titulo: valor }));
  }

  actualizarDescripcion(valor: string): void {
    this.form.update((f) => ({ ...f, descripcion: valor }));
  }

  actualizarUbicacion(valor: string): void {
    this.form.update((f) => ({ ...f, ubicacion: valor }));
  }

  actualizarEtiqueta(valor: number): void {
    this.form.update((f) => ({ ...f, id_etiqueta: Number(valor) }));
  }
}
