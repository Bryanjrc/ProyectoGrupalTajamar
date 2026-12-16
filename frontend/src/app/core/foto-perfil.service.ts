import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from './auth.service';

@Injectable({ providedIn: 'root' })
export class FotoPerfilService {
  private readonly auth = inject(AuthService);
  private readonly clave = computed(() => {
    const alumno = this.auth.perfil()?.alumno;
    return alumno ? `campusflow.foto.${alumno.id_alumno}` : null;
  });
  private readonly revision = signal(0);
  readonly fallida = signal('');
  readonly local = computed(() => {
    this.revision();
    const clave = this.clave();
    try { return clave ? localStorage.getItem(clave) : null; }
    catch { return null; }
  });
  readonly url = computed(() => {
    const foto = this.local() || this.auth.perfil()?.alumno.imagen?.trim();
    return foto && foto !== this.fallida() && /^(https:\/\/|data:image\/jpeg;base64,)/i.test(foto) ? foto : null;
  });

  async cambiar(archivo: File | null) {
    const clave = this.clave();
    if (!clave) return;
    if (!archivo) {
      localStorage.removeItem(clave);
    } else {
      if (!['image/png', 'image/jpeg', 'image/webp'].includes(archivo.type) || archivo.size > 5 * 1024 * 1024) {
        throw new Error('Imagen no admitida');
      }
      const imagen = await createImageBitmap(archivo);
      const lado = Math.min(imagen.width, imagen.height);
      const lienzo = document.createElement('canvas');
      lienzo.width = lienzo.height = 160;
      lienzo.getContext('2d')!.drawImage(imagen, (imagen.width - lado) / 2, (imagen.height - lado) / 2,
        lado, lado, 0, 0, 160, 160);
      imagen.close();
      localStorage.setItem(clave, lienzo.toDataURL('image/jpeg', 0.88));
    }
    this.fallida.set('');
    this.revision.update(n => n + 1);
  }
}
