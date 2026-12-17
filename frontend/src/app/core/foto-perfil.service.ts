import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from './auth.service';

@Injectable({ providedIn: 'root' })
export class FotoPerfilService {
  private readonly auth = inject(AuthService);
  readonly fallida = signal('');
  readonly url = computed(() => {
    const foto = this.auth.perfil()?.alumno.imagen?.trim();
    return foto && foto !== this.fallida() && /^(https:\/\/|data:image\/jpeg;base64,)/i.test(foto) ? foto : null;
  });
}
