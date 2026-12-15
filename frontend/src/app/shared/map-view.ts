import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  effect,
  input,
  signal,
  viewChild,
} from '@angular/core';
import * as L from 'leaflet';

export interface MapaPunto {
  lat: number;
  lng: number;
  titulo?: string;
  tipo?: 'origen' | 'destino' | 'punto';
}

@Component({
  selector: 'app-map-view',
  standalone: true,
  template: `<div #mapEl class="map-view" [style.height.px]="altura()"></div>`,
  styles: [
    `
      .map-view {
        width: 100%;
        border-radius: 16px;
        overflow: hidden;
        border: 1px solid var(--line);
        z-index: 0;
      }
    `,
  ],
})
export class MapView implements AfterViewInit, OnDestroy {
  readonly puntos = input<MapaPunto[]>([]);
  readonly altura = input(240);

  private readonly mapEl = viewChild.required<ElementRef<HTMLDivElement>>('mapEl');
  private readonly listo = signal(false);
  private map?: L.Map;
  private capa?: L.LayerGroup;

  constructor() {
    effect(() => {
      const puntos = this.puntos();
      if (!this.listo() || !this.map || !this.capa) return;
      this.dibujar(puntos);
    });
  }

  ngAfterViewInit(): void {
    this.map = L.map(this.mapEl().nativeElement, {
      center: [40.4168, -3.7038],
      zoom: 11,
      scrollWheelZoom: false,
      attributionControl: true,
    });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',
    }).addTo(this.map);
    this.capa = L.layerGroup().addTo(this.map);
    this.listo.set(true);
    setTimeout(() => this.map?.invalidateSize(), 0);
  }

  ngOnDestroy(): void {
    this.map?.remove();
    this.map = undefined;
  }

  private pinIcon(color: string): L.DivIcon {
    return L.divIcon({
      className: 'cf-map-pin',
      html: `<svg width="32" height="40" viewBox="0 0 32 40" xmlns="http://www.w3.org/2000/svg"><path d="M16 1C8.3 1 2 7.2 2 14.9 2 25 16 39 16 39s14-14 14-24.1C30 7.2 23.7 1 16 1Z" fill="${color}" stroke="#fff" stroke-width="2.5"/><circle cx="16" cy="15" r="5" fill="#fff"/></svg>`,
      iconSize: [32, 40],
      iconAnchor: [16, 39],
    });
  }

  private dibujar(puntos: MapaPunto[]): void {
    if (!this.map || !this.capa) return;
    this.capa.clearLayers();
    const validos = puntos.filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
    if (!validos.length) {
      this.map.setView([40.4168, -3.7038], 11);
      return;
    }
    for (const p of validos) {
      const color = p.tipo === 'destino' ? '#f59e0b' : p.tipo === 'origen' ? '#0e6b74' : '#2563eb';
      const marker = L.marker([p.lat, p.lng], { icon: this.pinIcon(color), keyboard: false });
      if (p.titulo) {
        const label = document.createElement('span');
        label.textContent = p.titulo;
        marker.bindTooltip(label, { direction: 'top', offset: [0, -34] });
      }
      marker.addTo(this.capa);
    }
    if (validos.length >= 2) {
      L.polyline(
        validos.map((p) => [p.lat, p.lng] as [number, number]),
        { color: '#0e6b74', weight: 3, opacity: 0.7, dashArray: '6 8' },
      ).addTo(this.capa);
    }
    if (validos.length === 1) {
      this.map.setView([validos[0].lat, validos[0].lng], 14);
    } else {
      const bounds = L.latLngBounds(validos.map((p) => [p.lat, p.lng] as [number, number]));
      this.map.fitBounds(bounds, { padding: [42, 42], maxZoom: 14 });
    }
  }
}
