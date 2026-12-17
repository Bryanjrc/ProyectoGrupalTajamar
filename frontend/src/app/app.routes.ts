import { Routes } from '@angular/router';
import { authGuard, loginGuard } from './core/auth.guard';
import { Login } from './features/login/login';
import { Shell } from './layout/shell';

export const routes: Routes = [
  {
    path: 'login',
    component: Login,
    canActivate: [loginGuard],
  },
  {
    path: '',
    component: Shell,
    canActivateChild: [authGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'eventos' },
      {
        path: 'eventos',
        loadComponent: () =>
          import('./features/eventos/eventos-lista').then((m) => m.EventosLista),
      },
      {
        path: 'eventos/:id',
        loadComponent: () =>
          import('./features/eventos/evento-detalle').then((m) => m.EventoDetalle),
      },
      {
        path: 'trayectos',
        loadComponent: () =>
          import('./features/trayectos/trayectos-lista').then((m) => m.TrayectosLista),
      },
      {
        path: 'trayectos/:id',
        loadComponent: () =>
          import('./features/trayectos/trayecto-detalle').then((m) => m.TrayectoDetalle),
      },
      {
        path: 'perfil',
        loadComponent: () =>
          import('./features/perfil/perfil').then((m) => m.Perfil),
      },
    ],
  },
  { path: '**', redirectTo: 'eventos' },
];
