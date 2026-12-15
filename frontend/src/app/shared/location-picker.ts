import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import * as L from 'leaflet';
import { Ubicacion, UbicacionCreate } from '../core/models';
import { etiquetaCorta } from '../core/format';
import { Icon } from './icon';

interface ResultadoNominatim {
  place_id: number;
  display_name: string;
  lat: string;
  lon: string;
  osm_type?: string;
  osm_id?: number;
}

@Component({
  selector: 'app-location-picker',
  standalone: true,
  imports: [Icon],
  templateUrl: './location-picker.html',
  styleUrl: './location-picker.css',
})
export class LocationPicker implements AfterViewInit, OnDestroy {
  private readonly http = inject(HttpClient);

  readonly label = input.required<string>();
  readonly placeholder = input('Busca una dirección o lugar...');
  readonly tipo = input<'origen' | 'destino'>('origen');
  readonly value = input<UbicacionCreate | null>(null);
  readonly frecuentes = input<Ubicacion[]>([]);
  readonly valueChange = output<UbicacionCreate | null>();

  readonly busqueda = signal('');
  readonly resultados = signal<ResultadoNominatim[]>([]);
  readonly buscando = signal(false);
  readonly errorBusqueda = signal<string | null>(null);
  readonly mostrarResultados = signal(false);
  readonly mapListo = signal(false);
  readonly etiquetaCorta = etiquetaCorta;

  private readonly mapEl = viewChild.required<ElementRef<HTMLDivElement>>('mapEl');
  private map?: L.Map;
  private marcador?: L.Marker;
  private capaFrecuentes?: L.LayerGroup;
  private debounce?: ReturnType<typeof setTimeout>;
  private secuencia = 0;
  private ultimoCentro = '';
  private resizeObserver?: ResizeObserver;

  readonly esFrecuente = computed(() => {
    const v = this.value();
    if (!v) return null;
    return (
      this.frecuentes().find(
        (f) =>
          (v.place_id_externo && f.place_id_externo === v.place_id_externo) ||
          (Math.abs(Number(f.latitud) - v.latitud) < 1e-5 && Math.abs(Number(f.longitud) - v.longitud) < 1e-5),
      ) ?? null
    );
  });

  constructor() {
    effect(() => {
      const v = this.value();
      const listo = this.mapListo();
      if (!listo || !this.map) return;
      this.pintarSeleccion(v);
    });
    effect(() => {
      const frecuentes = this.frecuentes();
      if (!this.mapListo() || !this.map) return;
      this.dibujarFrecuentes(frecuentes);
    });
  }

  ngAfterViewInit(): void {
    const el = this.mapEl().nativeElement;
    el.style.width = '100%';
    el.style.height = '190px';

    this.map = L.map(el, {
      center: [40.4168, -3.7038],
      zoom: 11,
      scrollWheelZoom: false,
      attributionControl: false,
    });
    const tileLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      subdomains: ['a', 'b', 'c'],
      maxZoom: 19,
      keepBuffer: 4,
      updateWhenIdle: false,
    });

    tileLayer.on('tileerror', (event: L.TileErrorEvent) => {
      const tile = event.tile as HTMLImageElement;
      const src = tile.src;
      if (tile.dataset['fallbackAplicado'] === '1') return;
      tile.dataset['fallbackAplicado'] = '1';
      if (src.includes('tile.openstreetmap.org')) {
        tile.src = src.replace('tile.openstreetmap.org', 'b.tile.openstreetmap.org');
      } else if (src.includes('b.tile.openstreetmap.org')) {
        tile.src = src.replace('b.tile.openstreetmap.org', 'c.tile.openstreetmap.org');
      }
    });

    tileLayer.addTo(this.map);

    this.capaFrecuentes = L.layerGroup().addTo(this.map);
    this.map.on('click', (e: L.LeafletMouseEvent) => {
      void this.elegirEnMapa(e.latlng.lat, e.latlng.lng);
    });

    this.mapListo.set(true);

    // El mapa vive dentro del modal; esperar a que se complete el layout evita
    // contenedores Leaflet de 0px o sin mosaicos (tiles) visibles.
    setTimeout(() => {
      this.map?.invalidateSize({ pan: false });
      this.map?.setView([40.4168, -3.7038], 11);
    }, 0);
    setTimeout(() => this.map?.invalidateSize({ pan: false }), 180);
    setTimeout(() => this.map?.invalidateSize({ pan: false }), 500);

    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => {
        this.map?.invalidateSize({ pan: false });
      });
      this.resizeObserver.observe(this.mapEl().nativeElement);
    }
  }

  ngOnDestroy(): void {
    if (this.debounce) clearTimeout(this.debounce);
    this.resizeObserver?.disconnect();
    this.resizeObserver = undefined;
    this.map?.remove();
    this.map = undefined;
  }

  private dibujarFrecuentes(frecuentes: Ubicacion[]): void {
    if (!this.capaFrecuentes) return;
    this.capaFrecuentes.clearLayers();
    for (const f of frecuentes) {
      const lat = Number(f.latitud);
      const lng = Number(f.longitud);
      if (!Number.isFinite(lat) || !Number.isFinite(lng)) continue;
      const marker = L.circleMarker([lat, lng], {
        radius: 5,
        color: '#ffffff',
        weight: 2,
        fillColor: '#0e6b74',
        fillOpacity: 0.85,
      });
      const label = document.createElement('span');
      label.textContent = etiquetaCorta(f.direccion_texto);
      marker.bindTooltip(label, { direction: 'top' });
      marker.on('click', () => this.seleccionarFrecuente(f));
      marker.addTo(this.capaFrecuentes);
    }
  }

  private pinIcon(): L.DivIcon {
    const color = this.tipo() === 'destino' ? '#f59e0b' : '#0e6b74';
    return L.divIcon({
      className: 'cf-map-pin',
      html: `<svg width="32" height="40" viewBox="0 0 32 40" xmlns="http://www.w3.org/2000/svg"><path d="M16 1C8.3 1 2 7.2 2 14.9 2 25 16 39 16 39s14-14 14-24.1C30 7.2 23.7 1 16 1Z" fill="${color}" stroke="#fff" stroke-width="2.5"/><circle cx="16" cy="15" r="5" fill="#fff"/></svg>`,
      iconSize: [32, 40],
      iconAnchor: [16, 39],
    });
  }

  private pintarSeleccion(v: UbicacionCreate | null): void {
    if (!this.map) return;
    if (!v) {
      if (this.marcador) {
        this.map.removeLayer(this.marcador);
        this.marcador = undefined;
      }
      return;
    }
    const latlng: [number, number] = [v.latitud, v.longitud];
    if (!this.marcador) {
      this.marcador = L.marker(latlng, { icon: this.pinIcon(), draggable: true, keyboard: false });
      this.marcador.on('dragend', () => {
        const pos = this.marcador?.getLatLng();
        if (pos) void this.elegirEnMapa(pos.lat, pos.lng);
      });
      this.marcador.addTo(this.map);
    } else {
      this.marcador.setLatLng(latlng);
    }
    const clave = `${v.latitud.toFixed(5)},${v.longitud.toFixed(5)}`;
    if (clave !== this.ultimoCentro) {
      this.ultimoCentro = clave;
      this.map.setView(latlng, Math.max(this.map.getZoom(), 14));
    }
  }

  onBuscar(valor: string): void {
    this.busqueda.set(valor);
    this.mostrarResultados.set(true);
    this.errorBusqueda.set(null);
    if (this.debounce) clearTimeout(this.debounce);
    const texto = valor.trim();
    if (texto.length < 3) {
      this.resultados.set([]);
      this.buscando.set(false);
      return;
    }
    this.debounce = setTimeout(() => void this.buscarNominatim(texto), 420);
  }

  private async buscarNominatim(texto: string): Promise<void> {
    const sec = ++this.secuencia;
    this.buscando.set(true);
    try {
      const res = await firstValueFrom(
        this.http.get<ResultadoNominatim[]>('https://nominatim.openstreetmap.org/search', {
          params: {
            q: texto,
            format: 'jsonv2',
            limit: '5',
            addressdetails: '0',
            'accept-language': 'es',
          },
        }),
      );
      if (sec !== this.secuencia) return;
      this.resultados.set(Array.isArray(res) ? res : []);
      if (!res.length) {
        this.errorBusqueda.set('Sin resultados. Prueba con otra dirección o elige un punto en el mapa.');
      }
    } catch {
      if (sec !== this.secuencia) return;
      this.resultados.set([]);
      this.errorBusqueda.set(
        'No se pudo buscar la dirección (sin conexión con OpenStreetMap). Usa los puntos frecuentes o haz clic en el mapa.',
      );
    } finally {
      if (sec === this.secuencia) this.buscando.set(false);
    }
  }

  seleccionarResultado(r: ResultadoNominatim): void {
    const lat = this.redondear(parseFloat(r.lat));
    const lon = this.redondear(parseFloat(r.lon));
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
    const placeId = r.osm_type && r.osm_id ? `osm:${r.osm_type}/${r.osm_id}` : null;
    this.emitir({
      direccion_texto: r.display_name.slice(0, 200),
      latitud: lat,
      longitud: lon,
      place_id_externo: placeId,
    });
    this.resultados.set([]);
    this.busqueda.set('');
    this.mostrarResultados.set(false);
    this.errorBusqueda.set(null);
  }

  seleccionarFrecuente(f: Ubicacion): void {
    this.emitir({
      direccion_texto: f.direccion_texto,
      latitud: this.redondear(Number(f.latitud)),
      longitud: this.redondear(Number(f.longitud)),
      place_id_externo: f.place_id_externo ?? null,
    });
    this.resultados.set([]);
    this.busqueda.set('');
    this.errorBusqueda.set(null);
  }

  private async elegirEnMapa(latRaw: number, lngRaw: number): Promise<void> {
    const lat = this.redondear(latRaw);
    const lng = this.redondear(lngRaw);
    this.errorBusqueda.set(null);
    let direccion = `Ubicación en el mapa (${lat.toFixed(5)}, ${lng.toFixed(5)})`;
    let placeId: string | null = null;
    try {
      const res = await firstValueFrom(
        this.http.get<{
          display_name?: string;
          osm_type?: string;
          osm_id?: number;
        }>('https://nominatim.openstreetmap.org/reverse', {
          params: { lat: String(lat), lon: String(lng), format: 'jsonv2', 'accept-language': 'es' },
        }),
      );
      if (res?.display_name) direccion = res.display_name.slice(0, 200);
      if (res?.osm_type && res?.osm_id) placeId = `osm:${res.osm_type}/${res.osm_id}`;
    } catch {
      this.errorBusqueda.set('No se pudo obtener la dirección del punto; puedes editarla en el campo de texto.');
    }
    this.emitir({
      direccion_texto: direccion,
      latitud: lat,
      longitud: lng,
      place_id_externo: placeId,
    });
  }

  editarDireccion(texto: string): void {
    const v = this.value();
    if (!v) return;
    const limpio = texto.trim().slice(0, 200);
    if (!limpio) return;
    this.emitir({ ...v, direccion_texto: limpio });
  }

  limpiar(): void {
    this.emitir(null);
    this.resultados.set([]);
    this.busqueda.set('');
    this.errorBusqueda.set(null);
  }

  private emitir(v: UbicacionCreate | null): void {
    this.valueChange.emit(v);
  }

  private redondear(n: number): number {
    return Math.round(n * 1e6) / 1e6;
  }
}
