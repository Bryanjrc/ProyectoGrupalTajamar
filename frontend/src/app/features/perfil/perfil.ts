import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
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
