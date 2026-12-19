import { Injectable, effect, signal } from '@angular/core';

const CLAVE = 'atajar.navidad';

/**
 * Modo navideño global. Aplica la clase `navidad` a <html> para que los
 * estilos decorativos (nieve, guirnalda, detalles) se activen en toda la web.
 * La preferencia se recuerda en localStorage.
 */
@Injectable({ providedIn: 'root' })
export class TemaNavidenoService {
  readonly activo = signal(this.leerPreferencia());

  constructor() {
    effect(() => {
      const activo = this.activo();
      document.documentElement.classList.toggle('navidad', activo);
      try {
        localStorage.setItem(CLAVE, activo ? '1' : '0');
      } catch {
        // Almacenamiento no disponible: la preferencia solo dura la sesión.
      }
    });
  }

  alternar(): void {
    this.activo.update(activo => !activo);
  }

  private leerPreferencia(): boolean {
    try {
      return localStorage.getItem(CLAVE) === '1';
    } catch {
      return false;
    }
  }
}
