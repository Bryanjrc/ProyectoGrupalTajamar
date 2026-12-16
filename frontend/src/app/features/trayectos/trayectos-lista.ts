import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError, desdeInputDatetimeLocal, etiquetaCorta, formatFechaHora, diasResumen, nombreCompleto, isoDiaLocal, TIPO_TRAYECTO_LABEL } from '../../core/format';
import { Evento, TipoTrayecto, Modalidad, TrayectoCreate, TrayectoPublico, TrayectoDetalleMiembro, Ubicacion, UbicacionCreate } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { RouterLink } from '@angular/router';
import { TrayectoDetalle } from './trayecto-detalle';
import { MapView, MapaPunto } from '../../shared/map-view';
import { LocationPicker } from '../../shared/location-picker';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-trayectos-lista',
  standalone: true,
  imports: [FormsModule, Icon, LocationPicker, MapView, TrayectoDetalle, RouterLink],
  templateUrl: './trayectos-lista.html',
  styleUrl: './trayectos-lista.css',
})
export class TrayectosLista {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);

  readonly cargando = signal(true);
  readonly creando = signal(false);
  readonly modalCrear = signal(false);
  readonly error = signal<string | null>(null);
  readonly tab = signal<'tablon' | 'mios'>('tablon');
  readonly tablon = signal<TrayectoPublico[]>([]);
  readonly mios = signal<TrayectoDetalleMiembro[]>([]);
  readonly frecuentes = signal<Ubicacion[]>([]);
  readonly eventos = signal<Evento[]>([]);

  readonly busqueda = signal('');
  readonly tipoFiltro = signal<TipoTrayecto | ''>('');
  readonly gastosFiltro = signal<boolean | null>(null);

  readonly origen = signal<UbicacionCreate | null>(null);
  readonly destino = signal<UbicacionCreate | null>(null);
  readonly tipo = signal<TipoTrayecto>('RECURRENTE');
  readonly modalidad = signal<Modalidad>('SOLO_IDA');
  readonly eventoId = signal<number | null>(null);
  readonly salida = signal('');
  readonly regreso = signal('');
  readonly dias = signal<number[]>([]);
  readonly tipoLabel = TIPO_TRAYECTO_LABEL;
  readonly rutina = computed(() => this.tipo() === 'RECURRENTE');
  readonly minimo = () => isoDiaLocal(new Date()) + 'T00:00';
  readonly plazas = signal(4);
  readonly divideGastos = signal(false);
  readonly reglas = signal('');

  readonly etiquetaCorta = etiquetaCorta;
  readonly formatFechaHora = formatFechaHora;
  readonly diasResumen = diasResumen;
  readonly nombreCompleto = nombreCompleto;
  readonly seleccionado = signal<number | null>(null);
  readonly activo = computed(() => this.mios().find(t => t.tipo_trayecto === 'RECURRENTE' && t.usuario_unido && !t.es_conductor && t.estado_administrativo === 'ACTIVO'));
  readonly tipos = [
    { id: '', texto: 'Disponibles' }, { id: 'RECURRENTE', texto: 'Recurrentes' }, { id: 'EVENTO', texto: 'De evento' },
    { id: 'OTROS', texto: 'Otros' },
  ] as const;
  readonly filtrados = computed(() => {
    const q = this.busqueda().toLowerCase().trim();
    return this.tablon().filter(t =>
      (this.gastosFiltro() === null || t.divide_gastos === this.gastosFiltro()) &&
      [t.origen.direccion_texto,t.destino.direccion_texto,t.titulo_evento,t.descripcion_reglas]
        .some(v => v?.toLowerCase().includes(q)));
  });
  contar(tipo: TipoTrayecto | '') {
    return this.filtrados().filter(t => !tipo || t.tipo_trayecto === tipo).length;
  }
  readonly visibles = computed(() => this.tab() === 'mios' ? this.mios() :
    this.filtrados().filter(t => !this.tipoFiltro() || this.tipoFiltro() === t.tipo_trayecto));
  readonly actual = computed(() => {
    const t = this.visibles().find(t => t.id_trayecto === this.seleccionado()) ?? this.visibles()[0];
    return this.mios().find(m => m.id_trayecto === t?.id_trayecto) ?? t;
  });
  readonly puntos = computed<MapaPunto[]>(() => {
    const t = this.actual();
    if (!t) return [];
    return [
      { lat: +t.origen.latitud, lng: +t.origen.longitud, titulo:t.origen.direccion_texto, tipo:'origen' },
      { lat: +t.destino.latitud, lng: +t.destino.longitud, titulo:t.destino.direccion_texto, tipo:'destino' },
    ];
  });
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
      const [tablon, frecuentes, eventos, mios] = await Promise.all([
        this.api.getTrayectos().toPromise().then((x) => x ?? []),
        this.api.getUbicacionesFrecuentes().toPromise().then((x) => x ?? []),
        this.api.getEventos().toPromise().then((x) => x ?? []),
        this.api.getMisTrayectos().toPromise().then((x) => x ?? []),
      ]);
      this.tablon.set(tablon);
      this.frecuentes.set(frecuentes);
      this.eventos.set(eventos);
      this.mios.set(mios);
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  cambiarTipo(tipo: TipoTrayecto): void {
    if ((tipo === 'RECURRENTE') !== this.rutina()) {
      this.salida.set('');
      this.regreso.set('');
    }
    this.tipo.set(tipo);
  }

  abrirCrear(): void {
    this.origen.set(null);
    this.destino.set(null);
    this.tipo.set('RECURRENTE');
    this.modalidad.set('SOLO_IDA');
    this.eventoId.set(null);
    this.salida.set('');
    this.regreso.set('');
    this.dias.set([]);
    this.plazas.set(4);
    this.divideGastos.set(false);
    this.reglas.set('');
    this.modalCrear.set(true);
  }

  toggleDia(dia: number): void {
    this.dias.update((v) => v.includes(dia) ? v.filter((d) => d !== dia) : [...v, dia].sort((a, b) => a - b));
  }

  async crearTrayecto(): Promise<void> {
    if (this.creando()) return;
    const origen = this.origen();
    const destino = this.destino();
    if (!origen || !destino) {
      this.toast.error('Selecciona origen y destino');
      return;
    }
    if (!this.salida()) {
      this.toast.error(this.rutina() ? 'Indica la hora habitual' : 'Indica la fecha y hora de salida');
      return;
    }
    if (!this.rutina() && this.salida() < this.minimo()) {
      this.toast.error('La fecha de salida no puede ser anterior a hoy');
      return;
    }
    if (this.tipo() === 'EVENTO' && !this.eventoId()) {
      this.toast.error('Selecciona el evento asociado');
      return;
    }
    if (this.modalidad() === 'IDA_Y_VUELTA' &&
        (!this.regreso() || (this.rutina() ? this.regreso() === this.salida() : this.regreso() <= this.salida()))) {
      this.toast.error(this.rutina() ? 'Indica una hora de regreso distinta' : 'Indica un regreso posterior a la salida');
      return;
    }
    const payload: TrayectoCreate = {
      tipo_trayecto: this.tipo(),
      id_evento: this.tipo() === 'EVENTO' ? this.eventoId() : null,
      modalidad: this.modalidad(),
      origen,
      destino,
      fecha_hora_salida: desdeInputDatetimeLocal(this.salida()),
      fecha_hora_regreso: this.modalidad() === 'IDA_Y_VUELTA' ? desdeInputDatetimeLocal(this.regreso()) : null,
      dias_recurrencia: this.tipo() === 'RECURRENTE' ? this.dias() : [],
      plazas_totales: Number(this.plazas()),
      divide_gastos: this.divideGastos(),
      descripcion_reglas: this.reglas().trim() || null,
    };
    this.creando.set(true);
    try {
      const nuevo = await this.api.crearTrayecto(payload).toPromise();
      this.seleccionado.set(nuevo?.id_trayecto ?? null);
      this.busqueda.set('');
      this.tipoFiltro.set('');
      this.gastosFiltro.set(null);
      this.modalCrear.set(false);
      this.toast.ok('Trayecto publicado');
      await this.cargarInicial();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.creando.set(false);
    }
  }

}
