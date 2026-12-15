import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError, claveMes, nombreMes, sumarMeses, isoDiaLocal, desdeInputDatetimeLocal } from '../../core/format';
import { Etiqueta, Evento, EventoCreate, TipoEvento } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { RouterLink } from '@angular/router';
import { EventoDetalle } from './evento-detalle';
import { formatRango } from '../../core/format';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-eventos-lista',
  standalone: true,
  imports: [FormsModule, Icon, EventoDetalle, RouterLink],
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

  readonly vista = signal<'lista' | 'calendario'>(window.innerWidth < 640 ? 'lista' : 'calendario');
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
  readonly hoy = isoDiaLocal(new Date());
  readonly formatRango = formatRango;
  readonly seleccionado = signal<number | null>(null);
  readonly delMes = computed(() => {
    const q = this.busqueda().trim().toLowerCase();
    return this.eventos().filter(e =>
      (this.vista() === 'lista' || (e.fecha_inicio.slice(0,7) <= this.mes() && e.fecha_fin.slice(0,7) >= this.mes())) &&
      (!this.etiquetaFiltro() || e.id_etiqueta === this.etiquetaFiltro()) &&
      `${e.titulo} ${e.descripcion ?? ''}`.toLowerCase().includes(q));
  });
  readonly tipos = [
    { id: '', texto: 'Todos' }, { id: 'CONFERENCIA', texto: 'Conferencias' }, { id: 'HACKATHON', texto: 'Hackathons' },
  ] as const;
  contar(tipo: TipoEvento | '') {
    return this.delMes().filter(e => !tipo || e.tipo_evento === tipo).length;
  }
  readonly visibles = computed(() => this.delMes().filter(e => !this.tipoFiltro() || e.tipo_evento === this.tipoFiltro()));
  readonly actual = computed(() => this.visibles().find(e => e.id_evento === this.seleccionado()) ?? this.visibles()[0]);
  readonly dias = computed(() => {
    const [y, m] = this.mes().split('-').map(Number);
    const inicio = (new Date(y,m-1,1).getDay()+6)%7;
    const total = new Date(y,m,0).getDate();
    return Array.from({length: Math.ceil((inicio + total)/7)*7}, (_, i) => {
      const fecha = new Date(y,m-1,i-inicio+1);
      const iso = isoDiaLocal(fecha);
      const fuera = fecha.getMonth() !== m-1;
      return { iso, fuera, numero: fecha.getDate(), eventos: fuera ? [] :
        this.visibles().filter(e => e.fecha_inicio.slice(0,10) <= iso && e.fecha_fin.slice(0,10) >= iso) };
    });
  });

  actualizarEvento(evento: Evento) {
    this.eventos.update(lista => lista.map(e => e.id_evento === evento.id_evento ? evento : e));
  }

  seleccionar(id: number, panel: HTMLElement) {
    this.seleccionado.set(id);
    if (window.innerWidth < 1280) requestAnimationFrame(() => panel.scrollIntoView({behavior: 'smooth'}));
    else panel.scrollTop = 0;
  }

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

  moverMes(delta: number): void {
    this.mes.set(sumarMeses(this.mes(), delta));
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
      const nuevo = await this.api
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
      this.seleccionado.set(nuevo?.id_evento ?? null);
      await this.cargarInicial();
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
