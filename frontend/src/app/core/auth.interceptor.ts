import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import { AuthService } from './auth.service';
import { ToastService } from './toast.service';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const toast = inject(ToastService);

  const esApi = req.url.startsWith(environment.apiUrl);
  const esLogin = req.url.endsWith('/auth/login');
  let peticion = req;

  const token = auth.sesion()?.access_token;
  if (esApi && !esLogin) {
    if (token) {
      peticion = req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
    }
  }

  return next(peticion).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse && error.status === 401 && esApi && !esLogin
          && token === auth.sesion()?.access_token) {
        const estabaAutenticado = auth.autenticado();
        auth.cerrarSesion(false);
        if (estabaAutenticado) {
          toast.error('Tu sesión ha caducado. Vuelve a iniciar sesión.');
        }
        const urlActual = router.url;
        void router.navigate(['/login'], {
          queryParams: urlActual && !urlActual.startsWith('/login') ? { returnUrl: urlActual } : {},
        });
      }
      return throwError(() => error);
    }),
  );
};
