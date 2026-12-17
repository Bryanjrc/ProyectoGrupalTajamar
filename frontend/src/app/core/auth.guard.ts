import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from './auth.service';

export const authGuard: CanActivateFn = (_, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  if (auth.autenticado() && !auth.seleccionPendiente()) return true;
  return router.createUrlTree(['/login'], {
    queryParams: state.url === '/eventos' ? {} : { returnUrl: state.url },
  });
};

export const loginGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  if (auth.autenticado() && !auth.seleccionPendiente()) return router.createUrlTree(['/eventos']);
  return true;
};
