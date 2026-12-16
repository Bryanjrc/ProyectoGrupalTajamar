import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { FotoPerfilService } from '../../core/foto-perfil.service';
import { ToastService } from '../../core/toast.service';
import { colorAvatar, iniciales, formatFechaHora } from '../../core/format';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-perfil',
  standalone: true,
  imports: [RouterLink, Icon],
  templateUrl: './perfil.html',
  styleUrl: './perfil.css',
})
export class Perfil {
  readonly auth = inject(AuthService);
  readonly foto = inject(FotoPerfilService);
  private readonly toast = inject(ToastService);

  async cambiarFoto(archivo: File | null) {
    try {
      await this.foto.cambiar(archivo);
    } catch {
      this.toast.error('No se pudo guardar la foto. Usa una imagen JPG, PNG o WebP de hasta 5 MB.');
    }
  }
  readonly perfil = this.auth.perfil;
  readonly cargando = this.auth.cargandoPerfil;
  readonly curso = this.auth.cursoActivo;
  readonly cursos = this.auth.cursos;

  readonly iniciales = computed(() => {
    const p = this.perfil();
    return p?.alumno ? iniciales(p.alumno.nombre, p.alumno.apellidos) : 'CF';
  });

  readonly color = computed(() => colorAvatar(this.auth.idCursoTajamar()));
  readonly formatFechaHora = formatFechaHora;

  refrescar(): void {
    void this.auth.refrescarPerfil();
  }
}
