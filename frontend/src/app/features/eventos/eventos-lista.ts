import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { extraerMensajeError, claveMes, nombreMes, sumarMeses, isoDiaLocal, desdeInputDatetimeLocal } from '../../core/format';
import { Etiqueta, Evento, EventoCreate, TipoEvento } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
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
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly cargando = signal(true);
  readonly guardando = signal(false);
  readonly modalAbierto = signal(false);
  readonly editando = signal<Evento | null>(null);
  readonly error = signal<string | null>(null);
  readonly eventos = signal<Evento[]>([]);
  readonly etiquetas = signal<Etiqueta[]>([]);
  readonly mostrarFiltros = signal(false);
  readonly vista = signal<'lista' | 'calendario'>('calendario');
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

  quitarEvento(id: number) {
    this.eventos.update(lista => lista.filter(e => e.id_evento !== id));
    this.seleccionado.set(null);
  }

  abrirEditar(e: Evento) {
    if (!e.puede_gestionar) return;
    this.editando.set(e);
    this.form.set({
      titulo: e.titulo, descripcion: e.descripcion, ubicacion: e.ubicacion,
      tipo_evento: e.tipo_evento, id_etiqueta: e.id_etiqueta,
      fecha_inicio: e.fecha_inicio, fecha_fin: e.fecha_fin,
    });
    this.modalAbierto.set(true);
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
        firstValueFrom(this.api.getEventos()),
        firstValueFrom(this.api.getEtiquetas()),
      ]);
      this.eventos.set(eventos);
      this.etiquetas.set(etiquetas);
      const id = this.route.snapshot.queryParamMap.get('editar');
      if (id) {
        const evento = eventos.find(e => e.id_evento === Number(id));
        if (evento?.puede_gestionar) {
          this.mes.set(evento.fecha_inicio.slice(0, 7));
          this.seleccionado.set(evento.id_evento);
          this.abrirEditar(evento);
        } else {
          this.toast.error('No puedes editar este evento.');
          void this.router.navigate(['/eventos'], { replaceUrl: true });
        }
      }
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
    const etiqueta = this.etiquetas()[0];
    if (!etiqueta) {
      this.toast.error('No se han podido cargar las etiquetas.');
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
    this.editando.set(null);
    this.modalAbierto.set(true);
  }

  cerrarFormulario(): void {
    if (this.guardando()) return;
    this.modalAbierto.set(false);
    const original = this.editando();
    if (original && this.route.snapshot.queryParamMap.has('editar')) {
      void this.router.navigate(['/eventos', original.id_evento], { replaceUrl: true });
    }
  }

  async guardarEvento(): Promise<void> {
    if (this.guardando()) return;
    const original = this.editando();
    const f = this.form();
    if (!f.titulo.trim() || !f.fecha_inicio || !f.fecha_fin) {
      this.toast.error('Completa título y fechas del evento');
      return;
    }
    if (f.fecha_inicio !== original?.fecha_inicio && f.fecha_inicio.slice(0, 10) < isoDiaLocal(new Date())) {
      this.toast.error('La fecha de inicio no puede ser anterior a hoy');
      return;
    }
    if (new Date(f.fecha_fin) <= new Date(f.fecha_inicio)) {
      this.toast.error('La fecha final debe ser posterior a la inicial');
      return;
    }
    this.guardando.set(true);
    try {
      const datos = {
        ...f,
        titulo: f.titulo.trim(),
        descripcion: f.descripcion?.trim() || null,
        ubicacion: f.ubicacion?.trim() || null,
        fecha_inicio: desdeInputDatetimeLocal(f.fecha_inicio),
        fecha_fin: desdeInputDatetimeLocal(f.fecha_fin),
      };
      const nuevo = await firstValueFrom(original
        ? this.api.editarEvento(original.id_evento, datos)
        : this.api.crearEvento(datos));
      this.toast.ok(original ? 'Cambios guardados' : 'Evento creado correctamente');
      this.guardando.set(false);
      this.cerrarFormulario();
      this.busqueda.set('');
      this.tipoFiltro.set('');
      this.etiquetaFiltro.set(null);
      this.mes.set(f.fecha_inicio.slice(0, 7));
      this.seleccionado.set(nuevo.id_evento);
      this.eventos.update(lista => [...lista.filter(e => e.id_evento !== nuevo.id_evento), nuevo]
        .sort((a, b) => a.fecha_inicio.localeCompare(b.fecha_inicio) || a.id_evento - b.id_evento));
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.guardando.set(false);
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
