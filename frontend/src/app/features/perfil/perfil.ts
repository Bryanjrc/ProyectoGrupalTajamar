import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { FotoPerfilService } from '../../core/foto-perfil.service';
import { colorAvatar, iniciales } from '../../core/format';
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
  readonly perfil = this.auth.perfil;
  readonly cargando = this.auth.cargandoPerfil;
  readonly curso = this.auth.cursoActivo;
  readonly cursos = this.auth.cursos;

  readonly iniciales = computed(() => {
    const p = this.perfil();
    return p?.alumno ? iniciales(p.alumno.nombre, p.alumno.apellidos) : 'A';
  });

  readonly color = computed(() => colorAvatar(this.auth.idCursoTajamar()));

  refrescar(): void {
    void this.auth.refrescarPerfil();
  }
}
