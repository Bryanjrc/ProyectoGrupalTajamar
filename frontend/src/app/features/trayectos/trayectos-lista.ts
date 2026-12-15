import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError, desdeInputDatetimeLocal } from '../../core/format';
import { Evento, TipoTrayecto, Modalidad, TrayectoCreate, TrayectoPublico, Ubicacion, UbicacionCreate } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { TrayectoCard } from '../../shared/trayecto-card';
import { LocationPicker } from '../../shared/location-picker';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-trayectos-lista',
  standalone: true,
  imports: [FormsModule, Icon, TrayectoCard, LocationPicker],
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
  readonly mios = signal<any[]>([]);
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
  readonly dias = signal<number[]>([1, 2, 3, 4, 5]);
  readonly plazas = signal(4);
  readonly divideGastos = signal(false);
  readonly reglas = signal('');

  readonly idCursoActual = this.auth.idCursoTajamar;
  readonly tituloTab = computed(() => this.tab() === 'tablon' ? 'Movilidad compartida' : 'Mis trayectos');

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

  async aplicarFiltros(): Promise<void> {
    this.cargando.set(true);
    this.error.set(null);
    try {
      if (this.tab() === 'tablon') {
        const items = await this.api.getTrayectos({
          q: this.busqueda().trim(),
          tipo_trayecto: this.tipoFiltro(),
          divide_gastos: this.gastosFiltro(),
        }).toPromise();
        this.tablon.set(items ?? []);
      } else {
        this.mios.set(await this.api.getMisTrayectos().toPromise() ?? []);
      }
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  cambiarTab(tab: 'tablon' | 'mios'): void {
    this.tab.set(tab);
    void this.aplicarFiltros();
  }

  abrirCrear(): void {
    const now = new Date();
    now.setSeconds(0, 0);
    const iso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}T${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    this.origen.set(null);
    this.destino.set(null);
    this.tipo.set('RECURRENTE');
    this.modalidad.set('SOLO_IDA');
    this.eventoId.set(null);
    this.salida.set(iso);
    this.regreso.set('');
    this.dias.set([1, 2, 3, 4, 5]);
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
      this.toast.error('Indica la fecha y hora de salida');
      return;
    }
    if (this.tipo() === 'RECURRENTE' && this.dias().length === 0) {
      this.toast.error('Selecciona al menos un día para el trayecto recurrente');
      return;
    }
    if (this.tipo() === 'EVENTO' && !this.eventoId()) {
      this.toast.error('Selecciona el evento asociado');
      return;
    }
    if (this.modalidad() === 'IDA_Y_VUELTA' && (!this.regreso() || this.regreso() <= this.salida())) {
      this.toast.error('Indica un regreso posterior a la salida');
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
      await this.api.crearTrayecto(payload).toPromise();
      this.modalCrear.set(false);
      this.toast.ok('Trayecto publicado');
      await this.cargarInicial();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    } finally {
      this.creando.set(false);
    }
  }

  async unirse(id: number): Promise<void> {
    try {
      await this.api.unirseTrayecto(id).toPromise();
      this.toast.ok('Te has unido al trayecto');
      await this.cargarInicial();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    }
  }

  async salir(id: number): Promise<void> {
    try {
      await this.api.salirTrayecto(id).toPromise();
      this.toast.ok('Has salido del trayecto');
      await this.cargarInicial();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    }
  }

  async cancelar(id: number): Promise<void> {
    try {
      await this.api.cancelarTrayecto(id).toPromise();
      this.toast.ok('Trayecto cancelado');
      await this.cargarInicial();
    } catch (err) {
      this.toast.error(extraerMensajeError(err));
    }
  }
}
